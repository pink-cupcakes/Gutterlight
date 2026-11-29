"""Verify changed candidate artifacts are regular, bounded files."""
from common import ROOT, Rejected, workspace
from scope import changed_paths


def check(state):
    for name in changed_paths(state["baseline"]):
        path = workspace(name)
        if not path.exists():
            continue
        if not path.is_file() or path.stat().st_size > 10_000_000:
            raise Rejected(f"Invalid candidate artifact: {name}")
        if path.suffix in {".js", ".mjs", ".ts", ".tsx", ".html", ".css", ".md", ".json"}:
            content = path.read_text()
            if any(line.startswith(("<<<<<<< ", ">>>>>>> ")) for line in content.splitlines()):
                raise Rejected(f"Unresolved conflict marker: {name}")
    return "Changed files passed artifact checks."
