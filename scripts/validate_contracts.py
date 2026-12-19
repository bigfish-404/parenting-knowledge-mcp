#!/usr/bin/env python3
"""离线验证固定上游、原版 IR 和育儿 sidecar；不执行语义或医学审核。"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from functools import cache
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
UPSTREAM = ROOT / "vendor/knowledge-distillation"
spec = importlib.util.spec_from_file_location("upstream_validate_ir", UPSTREAM / "scripts/validate_ir.py")
upstream = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upstream)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def verify_vendor() -> int:
    lock = json.loads((ROOT / "vendor/upstream-lock.json").read_text())
    require(lock["license"] == "MIT", "unexpected upstream license")
    for relative, expected in lock["files"].items():
        path = UPSTREAM / relative
        require(path.is_file(), f"upstream missing: {relative}")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                f"upstream modified: {relative}")
    return len(lock["files"])


def resolve_pointer(value, pointer: str):
    require(pointer.startswith("/"), f"invalid field pointer: {pointer}")
    for token in pointer[1:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        require(not isinstance(value, list) or token.isdecimal(), f"invalid list index: {pointer}")
        try:
            value = value[int(token)] if isinstance(value, list) else value[token]
        except (KeyError, IndexError, TypeError):
            raise ValueError(f"unknown field pointer: {pointer}") from None
    return value


@cache
def validators():
    ir_schema = yaml.safe_load((UPSTREAM / "schemas/knowledge.schema.yaml").read_text())
    side_schema = json.loads((ROOT / "schemas/parenting-sidecar.schema.json").read_text())
    return Draft202012Validator(ir_schema, format_checker=FormatChecker()), Draft202012Validator(side_schema)


def validate_pair(ir_path: Path, sidecar_path: Path) -> tuple[dict, dict]:
    ir = upstream.validate(ir_path)
    ir_validator, side_validator = validators()
    ir_validator.validate(ir)
    sidecar = json.loads(sidecar_path.read_text())
    side_validator.validate(sidecar)
    require(sidecar["ir_id"] == ir["metadata"]["id"], "sidecar ir_id mismatch")
    seen = set()
    for claim in sidecar["claims"]:
        cid = claim["claim_id"]
        require(cid not in seen, f"duplicate claim_id: {cid}")
        seen.add(cid)
        ref = claim["ir_item"]
        items = [item for item in ir[ref["section"]] if item["id"] == ref["id"]]
        require(len(items) == 1, f"IR item not uniquely resolved: {ref}")
        item = items[0]
        bindings = {b["id"]: b for b in claim["evidence_bindings"]}
        require(len(bindings) == len(claim["evidence_bindings"]), "duplicate evidence binding")
        for binding in bindings.values():
            require(binding["ir_evidence_index"] < len(item["evidence"]), "dangling IR evidence index")
            for pointer in binding["fields"]:
                resolve_pointer(claim, pointer)

        def supported(field: str, refs: list[str] | None = None) -> None:
            chosen = bindings if refs is None else refs
            require(all(eid in bindings for eid in chosen), f"dangling evidence ref: {field}")
            require(any(bindings[eid]["relation"] == "supports"
                        and field in bindings[eid]["fields"] for eid in chosen),
                    f"field lacks supporting binding: {field}")

        supported("/statement")
        for field in ("actions", "boundaries"):
            for i, element in enumerate(claim[field]):
                supported(f"/{field}/{i}", element["evidence_refs"])
        for field in ("conditions", "exclusions"):
            for i, element in enumerate(claim["applicability"][field]):
                supported(f"/applicability/{field}/{i}", element["evidence_refs"])
        age = claim["applicability"]["age"]
        low, high = age["min_months"], age["max_months"]
        if age["basis"] == "unknown":
            require(low is None and high is None and not age["evidence_refs"],
                    "unknown age must not contain inferred bounds or evidence refs")
        else:
            require(low is not None or high is not None, "known age needs a bound")
            supported("/applicability/age", age["evidence_refs"])
            if age["basis"] == "inferred":
                require(any(item["evidence"][bindings[eid]["ir_evidence_index"]]["type"] == "inference"
                            for eid in age["evidence_refs"]), "inferred age needs inference evidence")
        require(low is None or high is None or low <= high, "age bounds are reversed")
        freshness = claim["freshness"]
        if claim["risk"] != "routine":
            require(freshness["status"] != "not_time_sensitive", "medical claim needs freshness policy")
        if freshness["status"] == "checked":
            require(bool(freshness["record_id"]), "checked freshness needs a record")
        review = claim["review"]
        if review["status"] == "unreviewed":
            require(review["record_id"] is None, "unreviewed claim cannot claim a review record")
        else:
            require(bool(review["record_id"]), "reviewed claim needs a record")
        if claim["lifecycle"] == "active":
            require(review["status"] != "unreviewed", "unreviewed claim cannot become active")
            require(not sidecar["synthetic"], "synthetic claim cannot become active")
            require(all(item["evidence"][b["ir_evidence_index"]]["verification_status"] != "unverified"
                        for b in bindings.values() if b["relation"] == "supports"),
                    "active claim cannot rely on unverified evidence")
    return ir, sidecar


def main() -> None:
    count = verify_vendor()
    ir, sidecar = validate_pair(ROOT / "examples/synthetic/knowledge.yaml",
                               ROOT / "examples/synthetic/parenting-sidecar.json")
    text = (ROOT / "examples/synthetic/source.txt").read_text()
    for item in ir["principles"]:
        for evidence in item["evidence"]:
            require(evidence["locator"] in text and evidence["excerpt"] in text,
                    "synthetic fixture quote or locator drift")
    print(f"PASS: {count} upstream files unchanged; upstream schema + validator; "
          f"{len(sidecar['claims'])} synthetic claim sidecar + references.")
    print("Scope: structural/reference checks only; no real-book, model, medical or MCP validation.")


if __name__ == "__main__":
    main()
