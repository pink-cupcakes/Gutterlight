#!/usr/bin/env python3
"""Deterministic command nodes. Fabro owns all transitions and retries."""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from common import FACTORY, ROOT, STATE, Blocked, Rejected, canonical, digest, git, in_paths, ordered_tasks, policy, protected, read, relative, task_of, validate, write
from run_state import EVIDENCE, META, begin, candidate, correct, initialize, inventory, load, make_patch, remaining, report
import asset_stage
import verification
from evaluate_gate import evaluate, required_checks, review_errors
from scope import changed_paths

MILESTONE = STATE / "milestone.json"
FAILURES = EVIDENCE / "failures.json"


def fail_with_evidence(state, message, *, blocked=False):
    detail = str(message)
    if (not blocked and state["task"]["workflow"] in {"feature", "bugfix", "refactor"}
            and state["corrections"] >= state["task"]["limits"]["max_corrections"]):
        detail = f"No correction attempts remain. {detail}"
    write(FAILURES, {"reason": detail})
    saved = read(EVIDENCE / "candidate.json") if (EVIDENCE / "candidate.json").exists() else {}
    check_path = EVIDENCE / "checks.json"
    checked = read(check_path)["checks"] if check_path.exists() else {}
    report(state, "blocked" if blocked else "rejected", saved.get("artifact", "none"),
           {name: result["status"] for name, result in checked.items()}, reasons=[detail[:4500]],
           evidence=sorted(path.name for path in EVIDENCE.iterdir() if path.is_file()
                           and path.name != "evaluation.json"))


def validate_plan(state):
    plan = validate("plan", read(EVIDENCE / "plan.json"))
    for path in plan["files"]:
        name = relative(path)
        if name != path or protected(name) or not in_paths(name, state["task"]["allowed_paths"]):
            raise Rejected(f"Plan proposes an unauthorized concrete file: {path}")
    if state["task"]["workflow"] == "refactor" and not {"architecture_problem", "improvement_metric"} <= plan.keys():
        raise Rejected("Refactor plan requires an architecture problem and a measurable improvement")
    if state["task"]["workflow"] == "bugfix":
        investigation = read(EVIDENCE / "investigation.json")
        if not investigation.get("root_cause"):
            raise Rejected("Bugfix plan requires a diagnosed root cause")


def validate_context(state):
    data = read(EVIDENCE / "context.json")
    if not isinstance(data, dict) or set(data) != {"sources", "decisions", "gaps"}:
        raise Rejected("Context artifact needs sources, decisions, and gaps")
    for collection in data.values():
        if not isinstance(collection, list) or any(not isinstance(item, str) or not item.strip() for item in collection):
            raise Rejected("Context evidence must be a list of nonblank strings")
    if not data["sources"]:
        raise Rejected("Context needs at least one source")
    if state["task"]["workflow"] == "product" and not (ROOT / state["project"]["design"]["vision"]).is_file():
        raise Blocked("Approved product vision is missing")


def run_checks(state):
    before = candidate(state)
    results = {}
    failures = []
    workflow = state["task"]["workflow"]
    if workflow != "asset":
        write(EVIDENCE / "candidate.json", before)

    plan_path = EVIDENCE / "plan.json"
    if plan_path.is_file():
        allowed = set(read(plan_path)["files"])
        stray = set(before["files"]) - allowed
        if stray:
            raise Rejected(f"Changes outside the approved plan: {sorted(stray)}")

    def capture(name, run):
        try:
            results[name] = {"status": "pass", "evidence": run()}
        except Blocked:
            raise
        except (Rejected, OSError, ValueError, subprocess.SubprocessError) as error:
            failures.append(f"{name}: {error}")
            results[name] = {"status": "fail", "evidence": str(error)}

    for name in required_checks(state["task"]):
        if name == "reproduction":
            capture(name, lambda: verification.reproduce(state, original=False))
        elif name == "baseline_comparison":
            capture(name, lambda: verification.project_check(
                state, "regression", baseline_tests=True, log_name="baseline-on-candidate.log"))
        elif name in verification.STATIC:
            capture(name, lambda: verification.STATIC[name](state))
        elif name == "assets":
            capture(name, asset_stage.validate_processed)
        else:
            capture(name, lambda: verification.project_check(state, name))

    after = candidate(state)
    if before != after:
        failures.append("Candidate changed while deterministic checks were running")
    if workflow in {"feature", "bugfix", "refactor"} and not before["files"]:
        failures.append("Candidate contains no code or documentation changes")
    if state.get("allowed_prior_changes"):
        overwritten = set(before["files"]).intersection(state["allowed_prior_changes"])
        if overwritten:
            failures.append(f"Task overlaps already accepted task paths: {sorted(overwritten)}")

    artifact = read(EVIDENCE / "candidate.json")["artifact"]
    write(EVIDENCE / "checks.json", {"artifact": artifact, "workspace_artifact": before["artifact"], "checks": results})
    if failures:
        raise Rejected("; ".join(failures))
    print("Checks passed: " + ", ".join(results))


def check_review(state, role):
    artifact = read(EVIDENCE / "candidate.json")["artifact"]
    required = policy("acceptance")[state["task"]["workflow"]][role]
    acceptances = state["task"]["acceptance_criteria"] if role != "architecture_review" else []
    errors = review_errors(read(EVIDENCE / (role + ".json")), artifact, required, acceptances)
    if errors:
        raise Rejected("; ".join(errors))


def finalize(state):
    workflow = state["task"]["workflow"]
    checks = read(EVIDENCE / "checks.json")
    recorded = read(EVIDENCE / "candidate.json")
    actual = candidate(state)
    if checks["workspace_artifact"] != actual["artifact"]:
        raise Rejected("Candidate changed after deterministic checks")
    if workflow == "inspect":
        assess = validate("investigation", read(EVIDENCE / "investigation.json"))
        if recorded.get("assessment_sha256") != digest(canonical(assess)):
            raise Rejected("Assessment changed after critique")
    if workflow == "product":
        payload = read(EVIDENCE / "proposal.json")
        ordered_tasks(payload, state["project"])
        if recorded.get("proposal_sha256") != digest(canonical(payload)):
            raise Rejected("Proposal changed after review")
    if workflow == "asset":
        asset_stage.validate_processed()
    raw_reviews = {role: read(EVIDENCE / f"{role}.json") for role in policy("acceptance")[workflow]}
    evaluate(state["task"], recorded["artifact"], checks, raw_reviews)
    make_patch(state, list(actual["files"]))
    remaining(state)
    report(state, "accepted", recorded["artifact"], {key: value["status"] for key, value in checks["checks"].items()},
           evidence=sorted(path.name for path in EVIDENCE.iterdir() if path.is_file() and path.name != "evaluation.json"))


def bind_review_artifact(state, filename, kind):
    value = read(EVIDENCE / filename)
    if kind == "milestone":
        ordered_tasks(value, state["project"])
    else:
        validate(kind, value)
    sha = digest(canonical(value))
    entry = candidate(state)
    entry["artifact"] = f"sha256:{sha}"
    entry["proposal_sha256" if kind == "milestone" else "assessment_sha256"] = sha
    write(EVIDENCE / "candidate.json", entry)


def read_only_checks(state):
    subject = read(EVIDENCE / "candidate.json")
    git_candidate = candidate(state)
    scope = verification.STATIC["scope"](state)
    write(EVIDENCE / "checks.json", {"artifact": subject["artifact"], "workspace_artifact": git_candidate["artifact"],
                                   "checks": {"scope": {"status": "pass", "evidence": scope}}})


def activate(task_id):
    manifest = read(MILESTONE)
    master = manifest["state"]
    remaining(master)
    if digest(canonical(manifest["payload"])) != master["contract_sha256"]:
        raise Blocked("Milestone contract changed after validation")
    position = len(manifest["accepted"])
    if position >= len(manifest["order"]) or manifest["order"][position] != task_id:
        raise Blocked("Milestone graph differs from the approved task ordering")
    item = next(item for item in manifest["payload"]["tasks"] if task_of(item)["id"] == task_id)
    task = task_of(item)
    if set(task["dependencies"]) - set(manifest["accepted"]):
        raise Blocked(f"{task_id} has unfinished prerequisites")
    if EVIDENCE.exists():
        shutil.rmtree(EVIDENCE)
    base = manifest.get("accepted_tree", master["baseline"])
    if changed_paths(base):
        raise Blocked("Workspace diverged from the previously accepted milestone snapshot")
    begin(item, task, master["project"], baseline=base, deadline=master["deadline"],
          allowed=manifest["accepted_paths"])
    inventory(load())


def collect(task_id):
    manifest = read(MILESTONE)
    state = load()
    result = validate("evaluation", read(EVIDENCE / "evaluation.json"))
    if result["status"] != "accepted" or result["task_id"] != task_id or state["task"]["id"] != task_id:
        raise Blocked(f"Required task did not produce accepted evidence: {task_id}")
    paths = set(changed_paths(state["baseline"]))
    if paths.intersection(manifest["accepted_paths"]):
        raise Blocked("A milestone task overwrote earlier accepted changes")
    shutil.copytree(EVIDENCE, STATE / "tasks" / task_id)
    manifest["accepted"].append(task_id)
    manifest["accepted_paths"].extend(sorted(paths))
    from scope import snapshot_index
    with snapshot_index(state["baseline"]) as index:
        manifest["accepted_tree"] = index("write-tree").decode().strip()
    write(MILESTONE, manifest)


def integrated():
    manifest = read(MILESTONE)
    state = manifest["state"]
    if manifest["accepted"] != manifest["order"]:
        raise Blocked("Milestone is missing accepted task artifacts. Prepare it with the native graph compiler.")
    remaining(state)
    if changed_paths(manifest["accepted_tree"]):
        raise Blocked("Integrated workspace differs from the accepted task snapshots")
    if EVIDENCE.exists():
        shutil.rmtree(EVIDENCE)
    state["integrated_paths"] = sorted(set(manifest["accepted_paths"]))
    write(META, state)
    write(EVIDENCE / "contract.json", manifest["payload"])
    write(EVIDENCE / "milestone-tasks.json", [
        read(STATE / "tasks" / task_id / "evaluation.json") for task_id in manifest["accepted"]
    ])
    run_checks(state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage")
    parser.add_argument("argument", nargs="?")
    args = parser.parse_args()
    if args.stage == "init":
        initialize(args.argument)
        return
    if args.stage == "activate":
        activate(args.argument)
        return
    if args.stage == "collect":
        collect(args.argument)
        return
    if args.stage == "integrated":
        integrated()
        return
    if args.stage == "reject" and not META.exists():
        raise Rejected("Contract validation failed before the run could begin")
    state = load()
    remaining(state)
    try:
        match args.stage:
            case "reject":
                path = EVIDENCE / "evaluation.json"
                if not path.exists() or read(path)["status"] == "accepted":
                    fail_with_evidence(state, "Required stage did not succeed")
                raise Rejected(read(path)["reasons"][0])
            case "inventory":
                inventory(state)
            case "context":
                validate_context(state)
            case "investigation":
                validate("investigation", read(EVIDENCE / "investigation.json"))
            case "plan":
                validate_plan(state)
            case "original":
                evidence = verification.reproduce(state, original=True)
                reproduction = EVIDENCE / "reproduction.test.js"
                write(EVIDENCE / "original-failure.json", {
                    "evidence": evidence,
                    "sha256": digest((EVIDENCE / "reproduction-before.log").read_bytes()),
                    "test_sha256": digest(reproduction.read_bytes()) if reproduction.exists() else None,
                })
                print(evidence)
            case "record-baseline":
                print(verification.project_check(state, "regression", baseline_tests=True, log_name="baseline.log"))
            case "checks":
                run_checks(state)
            case "check":
                name = args.argument
                if name in verification.STATIC:
                    print(verification.STATIC[name](state))
                else:
                    print(verification.project_check(state, name))
            case "review":
                check_review(state, args.argument)
            case "correction":
                correct(state)
            case "clear-reviews":
                for role in policy("acceptance")[state["task"]["workflow"]]:
                    (EVIDENCE / f"{role}.json").unlink(missing_ok=True)
            case "assessment":
                bind_review_artifact(state, "investigation.json", "investigation")
            case "proposal":
                plan = read(EVIDENCE / "milestone-plan.json")
                if not {"objective", "rationale", "integration", "candidate_tasks"} <= plan.keys():
                    raise Rejected("Milestone plan is missing its objective, rationale, integration or tasks")
                bind_review_artifact(state, "proposal.json", "milestone")
            case "read-only-checks":
                read_only_checks(state)
            case "library":
                asset_stage.library(state)
            case "reuse":
                asset_stage.reuse(state)
            case "generation-budget":
                asset_stage.generation_budget(state)
            case "raw":
                asset_stage.validate_raw(state)
            case "observations":
                asset_stage.validate_observations()
            case "process":
                asset_stage.process_asset()
            case "accepted":
                finalize(state)
            case "asset-cancelled":
                raise Blocked("Asset generation or visual assessment was declined")
            case _:
                raise Rejected(f"Unknown deterministic stage: {args.stage}")
    except (Blocked, Rejected, OSError, ValueError, subprocess.SubprocessError) as error:
        if args.stage not in {"correction", "reject"}:
            fail_with_evidence(state, error, blocked=isinstance(error, Blocked))
        raise


if __name__ == "__main__":
    try:
        main()
    except (Rejected, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"{'BLOCKED' if isinstance(error, Blocked) else 'REJECTED'}: {error}", file=sys.stderr)
        sys.exit(2 if isinstance(error, Blocked) else 1)
