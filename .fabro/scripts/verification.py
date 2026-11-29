"""Execute pinned checks against a disposable copy of the candidate."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import architecture
import artifacts
import complexity
import dependencies
import scope
from common import ROOT, Blocked, Rejected, digest, git, git_names, in_paths, protected, read
from run_state import EVIDENCE, remaining

STATIC = {
    "scope": scope.check, "architecture": architecture.check, "complexity": complexity.check,
    "dependencies": dependencies.check, "artifacts": artifacts.check,
}


def candidate_files(base):
    return sorted(set(git_names("ls-tree", "-r", "--name-only", "-z", base)
                      + scope.changed_paths(base)))


def run_project(state, command, log_name, *, baseline_tests=False, authored_test=None):
    with tempfile.TemporaryDirectory(prefix="fabro-check-") as directory:
        root = Path(directory)
        base = state["baseline"]
        roots = state["project"]["checks"]["test_roots"]
        for name in candidate_files(base):
            source = ROOT / name
            if protected(name) or source.is_symlink() or not source.is_file():
                continue
            if baseline_tests and in_paths(name, roots):
                continue
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        if baseline_tests:
            for name in git_names("ls-tree", "-r", "--name-only", "-z", base, "--", *roots):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(git("show", f"{base}:{name}", binary=True))
        if authored_test is not None:
            path, content = authored_test
            target = root / path
            if target.exists():
                raise Blocked("Authored reproduction would overwrite a project test")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        arguments = [str(ROOT / item) if item.startswith(".fabro/") else item for item in command]
        if sys.platform == "darwin" and "--allow-net" in arguments:
            loopback = ('(version 1) (allow default) (deny network*) '
                        '(allow network-inbound (local ip "localhost:*")) '
                        '(allow network-outbound (remote ip "localhost:*")) '
                        '(allow network-bind (local ip "localhost:*"))')
            arguments = ["/usr/bin/sandbox-exec", "-p", loopback, *arguments]
        env = {key: os.environ[key] for key in ("PATH", "TMPDIR", "LANG") if key in os.environ}
        log = EVIDENCE / log_name
        with log.open("w") as stream:
            try:
                result = subprocess.run(arguments, cwd=root, env=env, stdout=stream,
                                        stderr=subprocess.STDOUT, timeout=remaining(state))
            except subprocess.TimeoutExpired as error:
                raise Blocked(f"{log_name} exceeded the task runtime budget") from error
    return result.returncode, log


def project_check(state, name, *, baseline_tests=False, log_name=None):
    command = state["project"]["checks"][name]
    code, log = run_project(state, command, log_name or f"{name}.log", baseline_tests=baseline_tests)
    if code != 0:
        raise Rejected(f"{name} exited {code}. See {log.name}.")
    return f"{name} exited 0. Evidence: {log.name}."


def reproduce(state, *, original):
    request = state["task"]["reproduction"]
    if original and scope.changed_paths(state["baseline"]):
        raise Blocked("Original reproduction requires the unchanged baseline")
    config = state["project"]["checks"]["reproduction"]
    suite = request["suite"]
    authored_test = None
    if not original:
        evidence = read(EVIDENCE / "original-failure.json")
        if evidence["sha256"] != digest((EVIDENCE / "reproduction-before.log").read_bytes()):
            raise Blocked("Original reproduction evidence changed")
    if suite == "authored":
        configured = config["authored"]
        source = EVIDENCE / "reproduction.test.js"
        if not source.is_file() or source.stat().st_size > 40_000:
            raise Blocked("An authored reproduction test is required")
        authored_test = (configured, source.read_bytes())
        if not original and evidence["test_sha256"] != digest(authored_test[1]):
            raise Blocked("Authored reproduction changed after the original failure")
    else:
        configured = config["suites"][suite]
        if not git("show", f"{state['baseline']}:{configured}", check=False):
            raise Blocked(f"Reproduction suite is missing from baseline: {configured}")
    escaped = re.escape(request["case"])
    command = [arg.format(pattern=f"^{escaped}$", suite=configured) for arg in config["command"]]
    if suite in config.get("network_suites", []):
        command.insert(1, "--allow-net")
    name = "reproduction-before.log" if original else "reproduction-after.log"
    code, log = run_project(state, command, name, baseline_tests=True, authored_test=authored_test)
    text = log.read_text()
    failed = re.search(r"^not ok \d+ - " + escaped + r"$", text, re.MULTILINE)
    passed = re.search(r"^ok \d+ - " + escaped + r"$", text, re.MULTILINE)
    if original and (code != 1 or not failed or "failureType: 'testCodeFailure'" not in text):
        raise Blocked(f"The specified test did not reproduce an assertion/test failure. See {name}.")
    if not original and (code != 0 or not passed or "# SKIP" in text):
        raise Rejected(f"The original test did not pass against the candidate. See {name}.")
    return f"{request['case']} {'failed before changes' if original else 'passed after changes'}. See {name}."
