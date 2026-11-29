import copy
import sys
import unittest
from pathlib import Path

FABRO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FABRO / "scripts"))

from common import Rejected, read
from evaluate_gate import evaluate, required_checks


class GateTests(unittest.TestCase):
    def setUp(self):
        self.task = read(FABRO / "fixtures" / "feature.json")
        self.artifact = "sha256:candidate"
        self.checks = {"artifact": self.artifact, "checks": {
            name: {"status": "pass", "evidence": "Actual passing check"} for name in required_checks(self.task)
        }}
        base = {"artifact": self.artifact, "findings": [], "criteria": {}, "evidence": ["Observed candidate file"]}
        self.reviews = {
            "architecture_review": copy.deepcopy(base) | {
                "criteria": dict.fromkeys(("naming", "placement", "cohesion", "necessity"), "pass")
            },
            "behavior_review": copy.deepcopy(base) | {
                "criteria": {"behavior": "pass"},
                "acceptance": [
                    {"criterion": criterion, "result": "pass", "evidence": ["Browser checklist in candidate"]}
                    for criterion in self.task["acceptance_criteria"]
                ],
            },
        }

    def evaluate(self):
        return evaluate(self.task, self.artifact, self.checks, self.reviews)

    def test_accepts_complete_evidence(self):
        self.evaluate()

    def test_rejects_partial_or_missing_deterministic_checks(self):
        self.checks["checks"]["build"]["status"] = "partially_succeeded"
        with self.assertRaisesRegex(Rejected, "build"):
            self.evaluate()

    def test_rejects_mismatched_candidate_and_unsatisfied_criterion(self):
        review = self.reviews["behavior_review"]
        review["artifact"] = "sha256:old"
        with self.assertRaisesRegex(Rejected, "different artifact"):
            self.evaluate()
        review["artifact"] = self.artifact
        review["acceptance"][0]["result"] = "fail"
        with self.assertRaisesRegex(Rejected, "did not pass"):
            self.evaluate()

    def test_rejects_missing_review_and_blocking_finding(self):
        architecture = self.reviews.pop("architecture_review")
        with self.assertRaisesRegex(Rejected, "Missing independent review"):
            self.evaluate()
        architecture["findings"] = [{
            "severity": "blocking", "category": "placement", "file": "docs/file",
            "description": "Blocking review finding", "required_correction": "Fix the placement",
        }]
        self.reviews["architecture_review"] = architecture
        with self.assertRaisesRegex(Rejected, "Blocking review finding"):
            self.evaluate()
