"""Immutable inputs, deadline accounting, and audit evidence in a Fabro workspace."""
import base64
import os
import subprocess
import sys
import time
from pathlib import Path

from common import (FACTORY, ROOT, STATE, Blocked, Rejected, canonical, digest, git, git_names,
                    ordered_tasks, parse_json, project_config, read, task_of, validate, validate_payload, write)

sys.path.insert(0, str(FACTORY / "checks"))
from scope import changed_paths, fingerprint

META = STATE / "current.json"
EVIDENCE = STATE / "evidence"


def remaining(state):
    seconds = state["deadline"] - time.monotonic()
    if seconds <= 0:
        raise Blocked("Task runtime budget exhausted")
    return seconds


def load():
    state = read(META)
    immutable = read(EVIDENCE / "contract.json")
    if digest(canonical(immutable)) != state["contract_sha256"] or task_of(immutable) != state["task"]:
        raise Blocked("Task contract integrity check failed")
    return state


def begin(payload, task, project, *, baseline=None, deadline=None, allowed=None):
    if baseline is None:
        baseline = git("rev-parse", "HEAD").strip()
    budget = time.monotonic() + task["limits"]["max_runtime_seconds"]
    state = {
        "task": task, "project": project, "baseline": baseline,
        "deadline": min(budget, deadline) if deadline else budget,
        "contract_sha256": digest(canonical(payload)), "corrections": 0, "generations": 0,
        "allowed_prior_changes": allowed or [],
    }
    write(META, state)
    write(EVIDENCE / "contract.json", payload)
    return state


def initialize(workflow):
    if META.exists():
        state = load()
        if not (STATE / "milestone.json").exists() or state["task"]["workflow"] != workflow:
            raise Blocked("Factory workspace already has an active run")
        remaining(state)
        return
    if STATE.exists():
        raise Blocked("Factory evidence directory must be fresh")
    raw = os.environ.get("FACTORY_PAYLOAD", "")
    if not raw:
        raise Blocked("No immutable contract supplied. Use scripts/prepare-run.py.")
    try:
        payload = parse_json(base64.b64decode(raw, validate=True))
    except (ValueError, TypeError) as error:
        raise Blocked("Invalid immutable contract payload") from error
    project = project_config(os.environ.get("FACTORY_PROJECT", "gutterlight"))
    task = validate_payload(workflow, payload, project)
    if task["dependencies"]:
        raise Blocked("Task has prerequisites and must be run as part of a milestone")
    if not (ROOT / project["marker"]).exists():
        raise Blocked(f"This checkout does not contain the {project['repository_name']} project")
    base = git("rev-parse", "HEAD").strip()
    if changed_paths(base):
        raise Blocked("Factory requires a clean, isolated checkout")
    state = begin(payload, task, project, baseline=base)
    context = os.environ.get("FACTORY_DESIGN_CONTEXT", "")
    if context:
        snapshot = parse_json(base64.b64decode(context, validate=True))
        write(STATE / "design-context.json", snapshot)
    if workflow == "product":
        previous = os.environ.get("FACTORY_PREVIOUS_OUTCOMES")
        outcomes = parse_json(base64.b64decode(previous, validate=True)) if previous else []
        write(EVIDENCE / "previous-outcomes.json", [validate("evaluation", item) for item in outcomes])
    if workflow == "milestone":
        tasks = ordered_tasks(payload, project)
        write(STATE / "milestone.json", {
            "state": state, "payload": payload, "order": [task_of(item)["id"] for item in tasks],
            "accepted": [], "accepted_paths": [],
        })
    print(f"Validated {workflow} contract {task['id']} at {base}.")


def report(state, status, artifact="none", checks=None, reasons=None, evidence=None):
    result = {
        "task_id": state["task"]["id"], "workflow": state["task"]["workflow"],
        "status": status, "artifact": artifact, "checks": checks or {},
        "reasons": reasons or [], "corrections": state["corrections"],
        "baseline": state["baseline"], "contract_sha256": state["contract_sha256"],
        "evidence": evidence or [],
    }
    write(EVIDENCE / "evaluation.json", validate("evaluation", result))
    print(f"{status.upper()}: {state['task']['id']}" + (f": {'; '.join(result['reasons'])}" if result["reasons"] else ""))
    return result


def candidate(state):
    sha, files = fingerprint(state["baseline"])
    return {"artifact": f"sha256:{sha}", "files": files, "baseline": state["baseline"]}


def make_patch(state, paths):
    if not paths:
        return
    index = STATE / "candidate.index"
    env = {**os.environ, "GIT_INDEX_FILE": str(index)}
    base = state["baseline"]
    commands = [("read-tree", base), ("--literal-pathspecs", "add", "-f", "-A", "--", *paths),
                ("diff", "--cached", "--no-ext-diff", "--no-textconv", "--binary", base, "--")]
    try:
        for args in commands:
            result = subprocess.run(
                ["git", "-c", "core.hooksPath=/dev/null", *args], env=env,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=remaining(state),
            )
        (EVIDENCE / "candidate.patch").write_bytes(result.stdout)
    finally:
        index.unlink(missing_ok=True)


def inventory(state):
    project = state["project"]
    write(EVIDENCE / "inventory.json", {
        "baseline": state["baseline"],
        "files": git_names("ls-tree", "-r", "--name-only", "-z", state["baseline"]),
        "project": project["id"], "design": project["design"],
        "allowed_candidate_paths": project["allowed_candidate_paths"],
        "project_prompts": f".fabro/projects/{project['id']}/prompts",
    })


def correct(state):
    if state["corrections"] >= state["task"]["limits"]["max_corrections"]:
        revision = read(EVIDENCE / "candidate.json")["artifact"]
        previous = read(EVIDENCE / "evaluation.json")
        report(state, "rejected", revision, previous["checks"],
               ["Correction budget exhausted", *previous["reasons"]],
               evidence=previous["evidence"])
        raise Rejected("Correction budget exhausted")
    state["corrections"] += 1
    write(META, state)
    print(f"Correction {state['corrections']} of {state['task']['limits']['max_corrections']}.")
