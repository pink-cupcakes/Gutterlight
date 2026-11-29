#!/usr/bin/env python3
import argparse
import sys

from common import Rejected, ordered_tasks, project_config, read, task_of, validate_payload

parser = argparse.ArgumentParser(description="Validate a factory contract and project constraints.")
parser.add_argument("file")
parser.add_argument("--project", default="gutterlight")
args = parser.parse_args()
try:
    payload = read(args.file)
    project = project_config(args.project)
    workflow = task_of(payload)["workflow"]
    validate_payload(workflow, payload, project)
    if workflow == "milestone":
        ordered_tasks(payload, project)
except (Rejected, OSError, KeyError, TypeError) as error:
    print(f"Invalid contract: {error}", file=sys.stderr)
    sys.exit(1)
print(f"Valid {workflow} contract {task_of(payload)['id']}.")
