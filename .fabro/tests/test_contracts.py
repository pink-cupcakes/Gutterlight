import copy
import sys
import tempfile
import unittest
from pathlib import Path

FABRO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FABRO / "scripts"))

from common import Rejected, ordered_tasks, project_config, read, validate, validate_payload


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.project = project_config("gutterlight")
        self.feature = read(FABRO / "fixtures" / "feature.json")

    def test_fixtures_match_their_contracts(self):
        for kind in ("inspect", "feature", "bugfix", "refactor", "asset", "product", "milestone"):
            with self.subTest(kind=kind):
                validate_payload(kind, read(FABRO / "fixtures" / f"{kind}.json"), self.project)

    def test_rejects_bad_budget_unknown_fields_and_path_traversal(self):
        for change in (
            {"limits": {"max_corrections": 3, "max_runtime_seconds": 10}},
            {"allowed_paths": ["docs/../.fabro/"]},
            {"allowed_paths": [".fabro/"]},
            {"objective": "   "},
            {"auto_merge": True},
        ):
            with self.subTest(change=change), self.assertRaises(Rejected):
                validate_payload("feature", self.feature | change, self.project)

    def test_duplicate_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.json"
            path.write_text('{"workflow":"feature","workflow":"inspect"}')
            with self.assertRaisesRegex(Rejected, "Duplicate"):
                read(path)

    def test_milestone_orders_and_rejects_missing_or_cyclic_dependencies(self):
        milestone = read(FABRO / "fixtures" / "milestone.json")
        next_task = copy.deepcopy(self.feature)
        next_task.update(id="GL-NEXT", dependencies=["GL-FEATURE"], allowed_paths=["docs/next.md"])
        milestone["tasks"].insert(0, next_task)
        self.assertEqual([item["id"] for item in ordered_tasks(milestone, self.project)], ["GL-FEATURE", "GL-NEXT"])
        milestone["tasks"][1]["dependencies"] = ["GL-NEXT"]
        with self.assertRaisesRegex(Rejected, "cycle"):
            ordered_tasks(milestone, self.project)
        milestone["tasks"][1]["dependencies"] = ["GL-MISSING"]
        with self.assertRaisesRegex(Rejected, "missing prerequisites"):
            ordered_tasks(milestone, self.project)

    def test_review_rejects_empty_evidence(self):
        with self.assertRaisesRegex(Rejected, "evidence"):
            validate("review", {"artifact": "candidate", "criteria": {}, "findings": [], "evidence": []})

    def test_asset_contract_rejects_impossible_alpha_combination(self):
        asset = read(FABRO / "fixtures" / "asset.json")
        asset["format"] = "JPEG"
        with self.assertRaisesRegex(Rejected, "transparency"):
            validate_payload("asset", asset, self.project)
