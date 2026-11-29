#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/../.."
for workflow in inspect feature bugfix refactor asset milestone product; do
  fabro --no-upgrade-check validate ".fabro/workflows/$workflow.fabro"
done
config=$(uv run --project .fabro --locked python .fabro/scripts/prepare-run.py .fabro/fixtures/milestone.json)
fabro --no-upgrade-check validate "${config%.toml}.fabro"
