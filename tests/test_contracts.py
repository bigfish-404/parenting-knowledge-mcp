"""验证数据边界会拒绝具体错误，不验证生成文案是否与实现相同。"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("contracts", ROOT / "scripts/validate_contracts.py")
contracts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contracts)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.ir_path = ROOT / "examples/synthetic/knowledge.yaml"
        self.sidecar = json.loads((ROOT / "examples/synthetic/parenting-sidecar.json").read_text())

    def check_mutation(self, change, message):
        data = copy.deepcopy(self.sidecar)
        change(data["claims"][0])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sidecar.json"
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, message):
                contracts.validate_pair(self.ir_path, path)

    def test_valid_fixture(self):
        _, data = contracts.validate_pair(self.ir_path, ROOT / "examples/synthetic/parenting-sidecar.json")
        self.assertTrue(data["synthetic"])

    def test_vendor_unchanged(self):
        self.assertGreater(contracts.verify_vendor(), 0)

    def test_dangling_ir_item(self):
        self.check_mutation(lambda c: c["ir_item"].update(id="PR-99"), "IR item not uniquely resolved")

    def test_dangling_evidence(self):
        self.check_mutation(lambda c: c["evidence_bindings"][0].update(ir_evidence_index=5),
                            "dangling IR evidence index")

    def test_action_needs_its_own_evidence_mapping(self):
        self.check_mutation(lambda c: c["actions"][0].update(evidence_refs=["E-99"]),
                            "dangling evidence ref")

    def test_statement_requires_support(self):
        self.check_mutation(lambda c: c["evidence_bindings"][0].update(relation="contradicts"),
                            "field lacks supporting binding")

    def test_age_cannot_be_guessed_as_unknown(self):
        self.check_mutation(lambda c: c["applicability"]["age"].update(min_months=6),
                            "unknown age must not")

    def test_known_age_requires_field_support(self):
        self.check_mutation(lambda c: c["applicability"]["age"].update(
            basis="source_explicit", min_months=6, evidence_refs=["E-01"]),
            "field lacks supporting binding")

    def test_age_bounds_not_reversed(self):
        def change(c):
            c["applicability"]["age"].update(basis="source_explicit", min_months=12,
                                             max_months=6, evidence_refs=["E-01"])
            c["evidence_bindings"][0]["fields"].append("/applicability/age")
        self.check_mutation(change, "age bounds are reversed")

    def test_medical_cannot_skip_freshness(self):
        self.check_mutation(lambda c: c.update(risk="medical"), "medical claim needs freshness policy")

    def test_cannot_promote_to_reviewed_without_record(self):
        self.check_mutation(lambda c: c["review"].update(status="independently_reviewed"),
                            "reviewed claim needs a record")

    def test_unreviewed_cannot_be_active(self):
        self.check_mutation(lambda c: c.update(lifecycle="active"), "unreviewed claim cannot")

    def test_synthetic_cannot_be_active(self):
        def change(c):
            c["lifecycle"] = "active"
            c["review"].update(status="model_checked", record_id="synthetic-test-review")
        self.check_mutation(change, "synthetic claim cannot")

    def test_binding_cannot_target_missing_field(self):
        self.check_mutation(lambda c: c["evidence_bindings"][0]["fields"].append("/fake_field"),
                            "unknown field pointer")


if __name__ == "__main__":
    unittest.main()
