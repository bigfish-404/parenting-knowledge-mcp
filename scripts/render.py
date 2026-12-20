"""Build AAP7 IR, review queue, and private-repository Markdown cards from local drafts.

Run from any directory with .venv/bin/python scripts/render.py. The JSONL columns are
section_id, exact excerpt, domain, question, paraphrased claim, min and max months
(inclusive or null), risk, optional {kind, actions, boundaries, conditions, exclusions}.
Only local/reviewed.json can promote a model draft. Its format is {claim_id: sha256(statement)}.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

if __package__:
    from .validate_contracts import ROOT, require, validate_pair, verify_vendor
else:
    from validate_contracts import ROOT, require, validate_pair, verify_vendor

TITLE = "美国儿科学会育儿百科（第七版）"
SOURCE = "aap7"


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def atomic(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as f:
        f.write(text)
    Path(f.name).replace(path)


def read_rows(folder, sections):
    batches = defaultdict(list)
    errors = []
    for path in sorted(folder.glob("*.jsonl")):
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                require(isinstance(row, list) and len(row) in (8, 9), "expected 8 or 9 fields")
                sid, excerpt, _, question, statement, *_ = row
                section = sections[sid]
                require(section["eligible"], "excluded section")
                require(all(isinstance(s, str) and s.strip() for s in (excerpt, question, statement)),
                        "empty excerpt, question or statement")
                require(excerpt in section["text"], f"{sid}: excerpt not found")
                require(statement not in section["text"], f"{sid}: paraphrase required")
                require("\n" not in question and "```" not in question + statement, "invalid Markdown")
                batches[sid].append(row)
            except (KeyError, TypeError, ValueError) as exc:
                errors.append(f"{path.name}:{number}: {exc}")
    require(not errors, "\n".join(errors))
    require(batches, "no eligible draft rows")
    return batches


def build_item(row, section, index, revision, reviewed):
    sid, excerpt, domain, question, statement, low, high, risk = row[:8]
    extra = row[8] if len(row) == 9 else {}
    require(isinstance(extra, dict) and set(extra) <= {
        "kind", "actions", "conditions", "exclusions", "boundaries"}, "unknown sidecar attribute")
    start = section["text"].index(excerpt)
    # A revised edition, locator, scope or excerpt cannot inherit a previous review.
    anchor = [revision, section["locator"], sha(section["text"]), row[:4], row[5:]]
    cid = "CLM-aap7-" + sha(json.dumps(anchor, sort_keys=True))[:20]
    digest = sha(statement)
    active = reviewed.get(cid) == digest
    item_id = f"PR-{index:03d}"
    evidence = dict(type="citation", source_ref=SOURCE, locator=section["locator"],
                    verification_status="source_supported" if active else "unverified",
                    excerpt=excerpt, note=f"sha256={revision} [{start},{start+len(excerpt)})")
    principle = dict(id=item_id, name=question, statement=statement, evidence=[evidence])
    fields = ["/statement"]
    known = low is not None or high is not None
    if known:
        fields.append("/applicability/age")
    age = dict(min_months=low, max_months=high, basis="source_explicit" if known else "unknown",
               evidence_refs=["E-01"] if known else [])

    def linked(name):
        values = extra.get(name, [])
        require(isinstance(values, list), f"{name} needs an array")
        prefix = "/applicability/" if name in ("conditions", "exclusions") else "/"
        fields.extend(f"{prefix}{name}/{i}" for i in range(len(values)))
        return [dict(text=value, evidence_refs=["E-01"]) for value in values]

    card = dict(
        claim_id=cid, revision=1, ir_item=dict(section="principles", id=item_id),
        statement=statement, kind=extra.get("kind", "recommendation" if extra.get("actions") else "observation"),
        domain=domain, questions=[question], tags=[],
        applicability=dict(age=age, conditions=linked("conditions"), exclusions=linked("exclusions")),
        actions=linked("actions"), boundaries=linked("boundaries"),
        evidence_bindings=[dict(id="E-01", ir_evidence_index=0, relation="supports", fields=fields)],
        risk=risk, freshness=dict(status="needs_current_check", reason="仅据第七版，未核对当前指南。", record_id=None),
        review=dict(status="model_checked" if active else "unreviewed",
                    record_id=f"{cid}@{digest}" if active else None),
        lifecycle="active" if active else "candidate",
        open_questions=[] if known else ["适用月龄待核对。"])
    source = dict(section_id=sid, locator=section["locator"], source_id=SOURCE, source_title=TITLE,
                  chapter=section["chapter"], section_title=section["title"], source_revision=revision,
                  origin="gpt-6.3-astra", evidence_start=start, evidence_end=start+len(excerpt))
    review = dict(claim_id=cid, section_id=sid, statement=statement, sha256=digest, excerpt=excerpt,
                  question=question, age=[low, high], risk=risk, domain=domain, extra=extra)
    return principle, card, source, review


def make_ir(section, principles, revision, date):
    return dict(
        metadata=dict(id="aap7-" + sha(section["id"])[:16], title=section["title"],
                      domain="parenting", ir_version="0.1", created_at=date),
        status=dict(maturity="draft"),
        sources=[dict(id=SOURCE, type="book", reference=f"{TITLE} sha256={revision}",
                      authors=["美国儿科学会"], access="private")],
        usage=dict(purpose="personal_learning", visibility="private", source_retention="full_source",
                   publication_review="blocked", publication_constraints=[
                       "no_source_text", "no_source_substitute_positioning", "review_cumulative_coverage"]),
        boundary=dict(include=[section["locator"]], exclude=["个体诊断", "未经核对的当下医学指令"]),
        principles=principles, frameworks=[], anti_patterns=[], open_questions=[],
        artifact=dict(requested_level="level_1", selected_level="level_1",
                      rationale="每条原则单独生成一张可追溯的卡片。", render_targets=["card"]))


def render(root=ROOT):
    verify_vendor()
    local = root / "local"
    revision = hashlib.sha256((root / (TITLE + ".epub")).read_bytes()).hexdigest()
    manifest = json.loads((local / "manifest.json").read_text())
    require(manifest["sha256"] == revision and manifest["source_id"] == SOURCE,
            "EPUB version mismatch, re-import required")
    data = json.loads((local / "sections.json").read_text())
    sections = {s["id"]: s for s in data}
    require(len(sections) == len(data), "duplicate section id")
    require(len(sections) == len(manifest["entries"]), "incomplete section set")
    for entry in manifest["entries"]:
        section = sections[entry["id"]]
        require(entry["digest"] == sha(section["text"]) and
                all(entry[k] == section[k] for k in ("title", "chapter", "locator")) and
                (entry["status"] != "excluded") == section["eligible"],
                f"section drift: {section['id']}")
    batches = read_rows(local / "drafts", sections)
    rejected_path = local / "rejected.json"
    rejected = json.loads(rejected_path.read_text()) if rejected_path.exists() else {}
    rec_path = local / "recommendations.json"
    recommendations = json.loads(rec_path.read_text()) if rec_path.exists() else {}
    reviewed_path = local / "reviewed.json"
    reviewed = json.loads(reviewed_path.read_text()) if reviewed_path.exists() else {}
    records = []
    outputs = {}
    today = datetime.now(ZoneInfo("Asia/Tokyo")).date().isoformat()
    with tempfile.TemporaryDirectory(dir=local) as tmp:
        for sid, rows in batches.items():
            section = sections[sid]
            items = [build_item(r, section, n, revision, reviewed) for n, r in enumerate(rows, 1)]
            for _, card, _, record in items:
                if card["lifecycle"] == "active" and recommendations.get(card["claim_id"]) == record["sha256"]:
                    card["kind"] = "recommendation"
                    card["actions"] = [dict(text=card["statement"], evidence_refs=["E-01"])]
                    card["evidence_bindings"][0]["fields"].append("/actions/0")
            ir = make_ir(section, [i[0] for i in items], revision, today)
            key = ir["metadata"]["id"]
            side = dict(schema_version="0.1", ir_id=key, synthetic=False, claims=[i[1] for i in items])
            ir_path = Path(tmp) / "knowledge.yaml"
            side_path = Path(tmp) / "parenting-sidecar.json"
            ir_path.write_text(dump(ir))
            side_path.write_text(dump(side))
            try:
                validate_pair(ir_path, side_path)
            except Exception as error:
                raise ValueError(f"invalid IR or card for {sid}: {error}") from error
            for p in (ir_path, side_path):
                outputs[local / "ir" / key / p.name] = p.read_text()
            for _, card, source, review in items:
                records.append(review)
                if card["claim_id"] in rejected and card["lifecycle"] != "active":
                    continue
                pathname = root / "knowledge/claims" / card["domain"] / (card["claim_id"] + ".md")
                require(pathname not in outputs, f"duplicate claim {pathname.name}")
                outputs[pathname] = f"# {review['question']}\n\n```claim\n{dump(card | source)}```\n"

    # Only replace previous unmodified render output. A manual edit needs reconciliation.
    ledger = local / "render-manifest.json"
    prior = json.loads(ledger.read_text())["files"] if ledger.exists() else {}
    files = {str(p.relative_to(root)): sha(value) for p, value in outputs.items() if p.suffix == ".md"}
    for rel in set(prior) | set(files):
        p = root / rel
        require(p.resolve().is_relative_to((root / "knowledge/claims").resolve())
                and p.name.startswith("CLM-aap7-") and p.suffix == ".md", "unsafe claim path")
        if p.exists():
            require(sha(p.read_text()) in (prior.get(rel), files.get(rel)), f"manual edit detected: {rel}")
    for path, value in outputs.items():
        atomic(path, value)
    for rel in prior.keys() - files.keys():
        (root / rel).unlink(missing_ok=True)
    atomic(local / "review_queue.jsonl", "".join(json.dumps(r, ensure_ascii=False)+"\n" for r in records))
    report = dict(source_revision=revision, eligible=sum(bool(s["eligible"]) for s in data),
                  sections_with_cards=len(batches), claims=len(records),
                  active=sum(reviewed.get(r["claim_id"]) == r["sha256"] for r in records))
    atomic(ledger, dump(dict(**report, files=files)))
    return report


if __name__ == "__main__":
    try:
        print(dump(render()))
    except ValueError as exc:
        sys.exit(str(exc))
