#!/usr/bin/env bash
set -euo pipefail
# The Zaun checkout must supply its actual verification commands.
npm run "$1"
