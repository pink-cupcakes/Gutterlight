import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from review_scope import review_scope


class ReviewScopeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.test")
        self.git("config", "user.name", "Test")
        (self.root / "original.txt").write_text("first\nsecond\n")
        self.base = self.commit("Base")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def test_counts_only_the_immediate_stack_slice(self):
        (self.root / "prerequisite.txt").write_text("prerequisite\n")
        prerequisite = self.commit("Prerequisite")
        (self.root / "original.txt").write_text("replacement\nsecond\n")
        head = self.commit("Candidate")
        result = review_scope(prerequisite, head, cwd=self.root)
        self.assertEqual(result["decision"], "within_budget")
        self.assertEqual(result["changed_lines"], 2)
        self.assertEqual(result["changed_files"], 1)
        self.assertEqual(result["merge_base"], prerequisite)

    def test_rename_and_binary_are_visible(self):
        self.git("mv", "original.txt", "renamed\tfile.txt")
        (self.root / "data.bin").write_bytes(b"\x00binary")
        head = self.commit("Move file and add binary")
        result = review_scope(self.base, head, cwd=self.root)
        self.assertEqual(result["decision"], "needs_review")
        self.assertEqual(result["changed_files"], 2)
        by_path = {entry["path"]: entry for entry in result["files"]}
        self.assertEqual(by_path["renamed\tfile.txt"]["renamed_from"], "original.txt")
        self.assertIsNone(by_path["data.bin"]["changed_lines"])

    def test_reports_a_split_at_either_limit(self):
        (self.root / "large.txt").write_text("a line\n" * 501)
        head = self.commit("Large")
        self.assertEqual(review_scope(self.base, head, cwd=self.root)["decision"], "split")
        for index in range(6):
            (self.root / f"small-{index}.txt").write_text("one\n")
        end = self.commit("Wide")
        result = review_scope(head, end, cwd=self.root)
        self.assertEqual(result["decision"], "split")
        self.assertEqual(result["changed_lines"], 6)
