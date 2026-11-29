import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

FABRO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FABRO / "scripts"), str(FABRO / "checks")]

from assets import inspect
from common import Rejected, read


class CheckTests(unittest.TestCase):
    def test_scope_includes_untracked_renames_and_deletions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*args):
                subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

            git("init", "-q")
            (root / "before.md").write_text("Original")
            git("add", ".")
            git("-c", "user.name=Tester", "-c", "user.email=test@example.test", "commit", "-qm", "base")
            (root / "before.md").rename(root / "renamed.md")
            (root / "protected.md").write_text("Untracked")
            code = """
import json, subprocess, sys
sys.path[:0] = sys.argv[1:]
from scope import changed_paths
base = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
print(json.dumps(changed_paths(base)))
"""
            result = subprocess.run(
                [sys.executable, "-c", code, str(FABRO / "scripts"), str(FABRO / "checks")],
                cwd=root, text=True, check=True, capture_output=True,
            )
            self.assertEqual(json.loads(result.stdout), ["before.md", "protected.md", "renamed.md"])

    def test_asset_checks_alpha_dimensions_and_sprite_gutters(self):
        request = read(FABRO / "fixtures" / "asset.json")
        request.update(width=16, height=16, grid={"columns": 2, "rows": 2, "padding": 1})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.png"
            image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
            for x in (3, 11):
                for y in (3, 11):
                    image.putpixel((x, y), (255, 255, 255, 255))
            image.save(path)
            self.assertEqual(inspect(path, request)["alpha_range"], [0, 255])
            image.putpixel((0, 0), (255, 255, 255, 255))
            image.save(path)
            with self.assertRaisesRegex(Rejected, "crosses gutter"):
                inspect(path, request)
            with self.assertRaisesRegex(Rejected, "dimensions"):
                inspect(path, request | {"width": 32})

    def test_milestone_snapshot_pins_untracked_candidate_without_creating_a_ref(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            driver = """
import subprocess, sys
from pathlib import Path
sys.path[:0] = sys.argv[1:]
from scope import changed_paths, snapshot_index

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

git("init", "-q")
Path("base.md").write_text("Base")
git("add", ".")
git("-c", "user.name=Tester", "-c", "user.email=test@example.test", "commit", "-qm", "base")
head = git("rev-parse", "HEAD")
Path("one.md").write_text("First accepted task")
with snapshot_index(head) as index:
    accepted = index("write-tree").decode().strip()
assert changed_paths(accepted) == []
Path("two.md").write_text("New candidate")
assert changed_paths(accepted) == ["two.md"]
Path("one.md").write_text("Overwritten earlier candidate")
assert changed_paths(accepted) == ["one.md", "two.md"]
assert git("rev-parse", "HEAD") == head
"""
            subprocess.run([sys.executable, "-c", driver, str(FABRO / "scripts"), str(FABRO / "checks")],
                           cwd=root, check=True, capture_output=True)

    def test_policy_denies_shell_and_reviewer_source_writes(self):
        from permissions import verify

        state = {"task": {"allowed_paths": ["dist/"]}}
        with self.assertRaisesRegex(Rejected, "shell is disabled"):
            verify({"node_id": "implement", "tool_name": "shell", "tool_input": {}}, state)
        with self.assertRaisesRegex(Rejected, "architecture_review cannot write"):
            verify({"node_id": "task_1.architecture_review", "tool_name": "write_file",
                    "tool_input": {"file_path": "dist/game.js"}}, state)
        with self.assertRaisesRegex(Rejected, "cannot write"):
            verify({"node_id": "implement", "tool_name": "write_file",
                    "tool_input": {"file_path": ".fabro/policies/acceptance.json"}}, state)

    def test_read_hook_checks_the_argument_used_by_fabro(self):
        from permissions import verify

        event = {"node_id": "inspect", "tool_name": "read_file",
                 "tool_input": {"paths": ["README.md"], "file_path": "/tmp/outside-factory-example"}}
        with self.assertRaisesRegex(Rejected, "outside the workspace"):
            verify(event, {})
