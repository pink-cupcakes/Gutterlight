"""Keep dependency and executable package metadata outside worker control."""
import json

from common import ROOT, Rejected, git
from scope import changed_paths


def check(state):
    project = state["project"]
    changed = set(changed_paths(state["baseline"]))
    for name in changed.intersection(project["dependency_manifests"]):
        if name != "package.json" or not (ROOT / name).is_file():
            raise Rejected(f"Dependency manifest changes require factory maintainer review: {name}")
        before = json.loads(git("show", f"{state['baseline']}:{name}"))
        after = json.loads((ROOT / name).read_text())
        for field in project["architecture"]["dependency_metadata_fields"]:
            if before.get(field) != after.get(field):
                raise Rejected(f"Protected package metadata changed: {field}")
    return "Dependency, script, and runtime metadata passed."
