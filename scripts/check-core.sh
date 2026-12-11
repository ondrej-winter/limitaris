#!/bin/sh
set -eu

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export UV_PROJECT_ENVIRONMENT="$scratch/venv"
export LIMITARIS_CHECK_CORE_ONLY=1
uv --version
uv sync --locked --group core-test --no-default-groups
uv run --no-sync python --version
uv run --no-sync pytest --version
uv run --no-sync pytest tests/core
