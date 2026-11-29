"""Fail-closed Fabro hook for repository access and per-stage evidence ownership."""
import json
import os
import sys
from pathlib import Path

from common import ROOT, Rejected, in_paths, policy, protected, read, workspace
from run_state import EVIDENCE, META, load, remaining


def verify(event, state):
    settings = policy("permissions")
    role = event["node_id"].rsplit(".", 1)[-1]
    name = event["tool_name"]
    arguments = event["tool_input"]
    if name in settings["linear_read_tools"] and role in settings["design_stages"]:
        return
    if name in settings["read_tools"]:
        if name == "read_many_files":
            paths = arguments.get("paths")
        elif name == "read_file":
            paths = [arguments.get("file_path")]
        else:
            paths = [arguments.get("path", ".")]
        if not isinstance(paths, list) or not paths:
            raise Rejected("Read tools must target workspace paths")
        for path in paths:
            target = workspace(path, allow_root=True)
            file = target.relative_to(ROOT).as_posix().casefold()
            if file.startswith((".git/", ".fabro/.venv/")) or file in {".git", ".fabro/.venv"}:
                raise Rejected("Git internals and the check environment are private")
            if file.startswith(".env") or "/.env" in file:
                raise Rejected("Environment files are private")
            if role == "behavior_review" and target == EVIDENCE / "architecture_review.json":
                raise Rejected("Behavioral review must use its own evidence")
            if role == "architecture_review" and target == EVIDENCE / "behavior_review.json":
                raise Rejected("Architectural review must use its own evidence")
        if name in {"glob", "grep"}:
            pattern = arguments.get("pattern" if name == "glob" else "glob_filter") or ""
            if Path(pattern).is_absolute() or ".." in Path(pattern).parts or "\\" in pattern:
                raise Rejected("Glob must stay inside the workspace")
        return
    if name in settings["write_tools"]:
        target = workspace(arguments.get("file_path", arguments.get("path")))
        file = target.relative_to(ROOT).as_posix()
        evidence = settings["evidence"].get(role)
        if evidence and target == EVIDENCE / evidence:
            if role == "prepare_reproduction" and state["task"]["reproduction"]["suite"] != "authored":
                raise Rejected("Use the reproduction test pinned by this contract")
            return
        if role in settings["candidate_stages"] and not protected(file) and in_paths(file, state["task"]["allowed_paths"]):
            plan = read(EVIDENCE / "plan.json")
            if file in plan["files"] and file not in state["allowed_prior_changes"]:
                return
        raise Rejected(f"{role} cannot write {file}")
    raise Rejected(f"{name} is disabled for {role}")


def main():
    event = read(os.environ["FABRO_HOOK_CONTEXT"])
    if event["event"] == "stage_start":
        if META.exists():
            remaining(load())
        return
    state = load()
    remaining(state)
    verify(event, state)


if __name__ == "__main__":
    try:
        main()
    except (Rejected, OSError, KeyError, TypeError) as error:
        print(json.dumps({"decision": "block", "reason": str(error)}))
        sys.exit(2)
