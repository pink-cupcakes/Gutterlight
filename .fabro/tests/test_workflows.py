import shutil
import subprocess
import unittest
from pathlib import Path

FABRO = Path(__file__).resolve().parents[1]
WORKFLOWS = {"inspect", "feature", "bugfix", "refactor", "asset", "milestone", "product"}


class WorkflowTests(unittest.TestCase):
    def test_graphs_have_native_bounds_and_fail_closed_routes(self):
        for name in WORKFLOWS:
            with self.subTest(name=name):
                graph = (FABRO / "workflows" / f"{name}.fabro").read_text()
                self.assertIn("default_max_retries=0", graph)
                self.assertNotIn('selection="random"', graph)
                self.assertRegex(graph, r"accepted \[goal_gate=true,")
                self.assertRegex(graph, r"rejected \[goal_gate=true,")
                for line in graph.splitlines():
                    if "script=" in line or "prompt=" in line:
                        self.assertRegex(line, r'timeout="\d+[sm]"')
                        self.assertRegex(line, r"max_visits=\d+")
                    if "script=" in line:
                        self.assertIn("shape=parallelogram", line)
                if name in {"feature", "bugfix", "refactor"}:
                    self.assertRegex(graph, r"repair \[.*max_visits=3")
                    self.assertIn('correction -> repair [condition="outcome=succeeded"]', graph)
                    self.assertIn('checks -> correction [condition="outcome=failed"]', graph)

    @unittest.skipUnless(shutil.which("fabro"), "Fabro CLI is not installed")
    def test_installed_fabro_validates_every_graph_and_expanded_milestone(self):
        completed = subprocess.run(
            [str(FABRO / "scripts" / "validate-workflows.sh")], cwd=FABRO.parent,
            capture_output=True, text=True, check=True,
        )
        self.assertEqual((completed.stdout + completed.stderr).count("Validation: OK"), 8)
