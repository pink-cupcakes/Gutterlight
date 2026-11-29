#!/usr/bin/env bash
set -euo pipefail
exec uv run --project .fabro --locked python .fabro/scripts/factory.py check regression
