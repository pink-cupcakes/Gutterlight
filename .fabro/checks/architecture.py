"""Check explicit project module boundaries and public export names."""
import re
from pathlib import Path

from common import ROOT, Rejected, git, in_paths
from scope import changed_paths

IMPORT = re.compile(
    r"""(?:\bfrom\s+|\bimport\s*(?:\(\s*)?)['"]([^'"]+)['"]"""
)
EXPORT = re.compile(
    r"\bexport\s+(?:default\b|(\w+)(?:\s+function)?\s+(\w+)|\{([^}]+)\})"
)


def exports(source):
    symbols = set()
    for match in EXPORT.finditer(source):
        kind, name, names = match.groups()
        if names:
            symbols.update(part.strip().split()[-1] for part in names.split(",") if part.strip())
        elif kind in {"async", "function", "const", "let", "var", "class", "interface", "type", "enum"}:
            symbols.add(name)
        elif kind is None:
            symbols.add("default")
    return symbols


def previous(base, name):
    return git("show", f"{base}:{name}", check=False)


def check(state):
    project = state["project"]
    rules = project["architecture"]
    errors = []
    for name in changed_paths(state["baseline"]):
        path = ROOT / name
        if path.suffix not in project["source_extensions"]:
            continue
        source = path.read_text() if path.is_file() else ""
        for spec in IMPORT.findall(source):
            if not spec.startswith("."):
                continue
            target = (path.parent / spec).resolve()
            if not target.is_relative_to(ROOT):
                errors.append(f"{name} imports outside the workspace: {spec}")
                continue
            target_name = target.relative_to(ROOT).as_posix()
            if in_paths(name, rules["state_modules"]) and in_paths(target_name, rules["presentation_modules"]):
                errors.append(f"{name} imports presentation module {target_name}")
        if (state["task"]["workflow"] == "refactor" and not state["task"].get("allow_interface_changes", False)
                and in_paths(name, rules["public_interface_roots"])):
            before = exports(previous(state["baseline"], name))
            after = exports(source)
            if before != after:
                errors.append(f"{name} changes public export names: {sorted(before ^ after)}")
    if errors:
        raise Rejected("; ".join(errors))
    return "Project module boundaries and applicable public export checks passed."
