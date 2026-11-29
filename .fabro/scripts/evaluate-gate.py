#!/usr/bin/env python3
"""Evaluate recorded evidence without invoking a model."""
import argparse
import sys

from common import Rejected, read, validate
from evaluate_gate import evaluate

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("task")
parser.add_argument("candidate")
parser.add_argument("checks")
parser.add_argument("reviews", nargs="+")
args = parser.parse_args()
try:
    from pathlib import Path

    evaluate(validate("task", read(args.task)), read(args.candidate)["artifact"],
             read(args.checks), {Path(path).stem: read(path) for path in args.reviews})
except (Rejected, OSError, KeyError) as error:
    print(f"Rejected: {error}", file=sys.stderr)
    sys.exit(1)
print("Accepted by deterministic policy.")
