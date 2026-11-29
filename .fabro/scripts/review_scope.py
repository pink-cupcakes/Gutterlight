"""Measure the diff a reviewer sees and return an advisory decision."""
import argparse
import json
import os
import subprocess

MAX_CHANGED_LINES = 500
MAX_CHANGED_FILES = 5


def review_scope(base, head="HEAD", *, cwd=None):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=cwd, stderr=subprocess.PIPE)

    base_commit = git("rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}").decode().strip()
    head_commit = git("rev-parse", "--verify", "--end-of-options", f"{head}^{{commit}}").decode().strip()
    merge_base = git("merge-base", base_commit, head_commit).decode().strip()
    output = git("diff", "--numstat", "-z", "--find-renames", "--no-ext-diff", "--no-textconv",
                 merge_base, head_commit, "--")
    records = iter(output.split(b"\x00"))
    files = []
    for record in records:
        if not record:
            break
        added, deleted, path = record.split(b"\t", 2)
        entry = {}
        if not path:
            entry["renamed_from"] = os.fsdecode(next(records))
            path = next(records)
        entry["path"] = os.fsdecode(path)
        entry["changed_lines"] = None if added == b"-" else int(added) + int(deleted)
        files.append(entry)

    changed_lines = sum(entry["changed_lines"] or 0 for entry in files)
    over_budget = changed_lines > MAX_CHANGED_LINES or len(files) > MAX_CHANGED_FILES
    reasons = []
    if changed_lines > MAX_CHANGED_LINES:
        reasons.append("Changed lines exceed the review limit.")
    if len(files) > MAX_CHANGED_FILES:
        reasons.append("Changed files exceed the review limit.")
    if any(entry["changed_lines"] is None for entry in files):
        reasons.append("Binary changes need direct review.")
    if not files:
        reasons.append("The diff is empty.")
    decision = "split" if over_budget else "needs_review" if reasons else "within_budget"
    return {
        "decision": decision,
        "base": base_commit,
        "merge_base": merge_base,
        "head": head_commit,
        "changed_lines": changed_lines,
        "changed_files": len(files),
        "limits": {"changed_lines": MAX_CHANGED_LINES, "changed_files": MAX_CHANGED_FILES},
        "reasons": reasons,
        "files": files,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="The immediate target branch of the PR")
    parser.add_argument("head", nargs="?", default="HEAD")
    args = parser.parse_args()
    try:
        report = review_scope(args.base, args.head)
    except subprocess.CalledProcessError as error:
        parser.error(error.stderr.decode(errors="replace").strip() or "Git could not compare the refs.")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
