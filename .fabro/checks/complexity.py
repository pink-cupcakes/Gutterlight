"""Bound changed-source growth and report approximate branch deltas."""
import re

from architecture import previous
from common import ROOT, Rejected, policy
from scope import changed_paths

BRANCH = re.compile(r"\b(?:if|case|for|while|catch)\b|\?\s*[^.?]|&&|\|\|")
NON_CODE = re.compile(r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`""")


def measure(text):
    code = NON_CODE.sub("", text)
    return sum(bool(line.strip()) for line in code.splitlines()), len(BRANCH.findall(code))


def check(state):
    rules = policy("architecture")
    lines = 0
    branches = 0
    for name in changed_paths(state["baseline"]):
        path = ROOT / name
        if path.suffix not in state["project"]["source_extensions"]:
            continue
        before_lines, before_branches = measure(previous(state["baseline"], name))
        after_lines, after_branches = measure(path.read_text() if path.exists() else "")
        delta = after_branches - before_branches
        if delta > rules["max_added_branches_per_file"]:
            raise Rejected(f"{name} increases branch tokens by {delta}")
        if name.startswith(state["project"]["runtime_root"] + "/"):
            lines += after_lines - before_lines
            branches += delta
    workflow = state["task"]["workflow"]
    cap = rules.get(f"max_{workflow}_added_lines")
    if cap is not None and lines > cap:
        raise Rejected(f"{workflow} adds {lines} runtime code lines; maximum is {cap}")
    return f"Runtime delta: {lines:+} code lines, {branches:+} branch tokens (heuristic)."
