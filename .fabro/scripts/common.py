"""Shared contract, policy, and workspace primitives for deterministic stages."""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path, PurePosixPath

ROOT = Path.cwd().resolve()
FACTORY = Path(__file__).resolve().parents[1]
STATE = ROOT / ".factory-run"
CONTRACTS = FACTORY / "contracts"


class Rejected(ValueError):
    pass


class Blocked(Rejected):
    pass


def parse_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise Rejected(f"Duplicate JSON property: {key}")
            result[key] = value
        return result

    def invalid(value):
        raise Rejected(f"Invalid JSON constant: {value}")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def read(path):
    return parse_json(Path(path).read_text())


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def policy(name):
    return read(FACTORY / "policies" / f"{name}.json")


def project_config(name):
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise Rejected("Invalid project ID")
    project = read(FACTORY / "projects" / name / "project.json")
    if project["id"] != name:
        raise Rejected("Project ID does not match its directory")
    return project


def relative(path):
    if not isinstance(path, str) or not path or "\\" in path or "\x00" in path:
        raise Rejected(f"Invalid workspace path: {path!r}")
    name = path.rstrip("/")
    parsed = PurePosixPath(name)
    if (not parsed.parts or parsed.is_absolute() or parsed.as_posix() != name
            or ".." in parsed.parts or name.startswith("-")):
        raise Rejected(f"Invalid workspace path: {path!r}")
    return name


def in_paths(name, entries):
    return any(
        name.startswith(entry) if entry.endswith("/") else name == entry
        for entry in entries
    )


def protected(name):
    folded = name.casefold()
    return (in_paths(folded, policy("permissions")["protected_paths"])
            or any(part in {".git", ".env"} or part.startswith(".env.") for part in folded.split("/")))


def workspace(path, *, allow_root=False):
    if not isinstance(path, str) or not path:
        raise Rejected("Tool path is missing")
    candidate = Path(path)
    if candidate.is_absolute():
        try:
            candidate = candidate.relative_to(ROOT)
        except ValueError as error:
            raise Rejected("Path is outside the workspace") from error
    name = candidate.as_posix()
    if name == "." and allow_root:
        return ROOT
    safe = relative(name)
    target = ROOT / safe
    for parent in [target, *target.parents]:
        if parent == ROOT:
            break
        if parent.is_symlink():
            raise Rejected(f"Symlinks are outside the authorized scope: {path}")
    return target


def git(*args, cwd=ROOT, binary=False, check=True):
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", *args], cwd=cwd, check=check,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=not binary, timeout=20,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    )
    return result.stdout


def git_names(*args):
    return [os.fsdecode(name) for name in git(*args, binary=True).split(b"\x00") if name]


def schema_errors(kind, data):
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    schemas = [read(path) for path in sorted(CONTRACTS.glob("*.schema.json"))]
    registry = Registry().with_resources((schema["$id"], Resource.from_contents(schema)) for schema in schemas)
    schema = next(schema for schema in schemas if schema["$id"].endswith("/" + kind + ".schema.json"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, registry=registry)
    errors = sorted(validator.iter_errors(data), key=lambda item: item.json_path)
    details = [f"{error.json_path}: {error.message[:320]}" for error in errors[:10]]
    if len(errors) > 10:
        details.append(f"{len(errors) - 10} further schema errors")
    return details


def validate(kind, data):
    errors = schema_errors(kind, data)
    if errors:
        raise Rejected(f"{kind} schema: " + "; ".join(errors))
    return data


def task_of(payload):
    return payload.get("task", payload)


def validate_task(project, task):
    validate("task", task)
    workflow = task["workflow"]
    limits = task["limits"]
    execution = policy("execution")
    if any(limits[name] > execution[name] for name in limits):
        raise Rejected("Task exceeds the execution policy limit")
    for entry in task["allowed_paths"]:
        name = relative(entry)
        if protected(name) or not in_paths(entry, project["allowed_candidate_paths"]):
            raise Rejected(f"Path outside project candidate scope: {entry}")
    if workflow in {"inspect", "product", "milestone"} and limits["max_corrections"]:
        raise Rejected(f"{workflow} has no correction stage")
    if workflow in {"inspect", "product", "asset"}:
        extra = set(task["required_checks"]) - set(execution["mandatory_checks"][workflow])
        if extra:
            raise Rejected(f"Unsupported checks for {workflow}: {sorted(extra)}")
    if task["id"] in task["dependencies"]:
        raise Rejected("Task cannot depend on itself")
    if workflow == "bugfix":
        suite = task["reproduction"]["suite"]
        configuration = project["checks"]["reproduction"]
        if suite not in configuration["suites"] and not (suite == "authored" and configuration.get("authored")):
            raise Rejected("Reproduction suite is not configured for this project")
    return task


def validate_payload(workflow, payload, project):
    kind = {"asset": "asset-request", "milestone": "milestone"}.get(workflow, "task")
    validate(kind, payload)
    task = validate_task(project, task_of(payload))
    if task["workflow"] != workflow:
        raise Rejected(f"Expected workflow {workflow}, received {task['workflow']}")
    if workflow == "asset":
        output = relative(payload["filename"])
        if not in_paths(output, [project["assets"]["library"] + "/"]) or not in_paths(output, task["allowed_paths"]):
            raise Rejected("Asset output must be in the authorized project asset library")
        if payload["max_generations"] > policy("execution")["max_generations"]:
            raise Rejected("Asset exceeds generation policy")
        if payload["format"] == "JPEG" and payload["transparency"] == "required":
            raise Rejected("JPEG cannot carry required transparency")
        if "grid" in payload and payload["transparency"] != "required":
            raise Rejected("Sprite grid validation requires transparent gutters")
    return task


def ordered_tasks(payload, project):
    from graphlib import CycleError, TopologicalSorter

    top = validate_payload("milestone", payload, project)
    tasks = {}
    if top["dependencies"]:
        raise Rejected("A milestone may depend only on its internal task graph")
    for item in payload["tasks"]:
        task = task_of(item)
        if task["workflow"] not in {"feature", "bugfix", "refactor", "asset"}:
            raise Rejected(f"Unsupported milestone task workflow: {task['workflow']}")
        validate_payload(task["workflow"], item, project)
        if task["id"] in tasks or task["id"] == top["id"]:
            raise Rejected(f"Duplicate milestone task ID: {task['id']}")
        tasks[task["id"]] = item
    graph = {key: sorted(task_of(item)["dependencies"]) for key, item in sorted(tasks.items())}
    for key, dependencies in graph.items():
        if set(dependencies) - tasks.keys():
            raise Rejected(f"{key} has missing prerequisites: {sorted(set(dependencies) - tasks.keys())}")
    try:
        return [tasks[key] for key in TopologicalSorter(graph).static_order()]
    except CycleError as error:
        raise Rejected(f"Milestone contains a dependency cycle: {error.args[1]}") from error
