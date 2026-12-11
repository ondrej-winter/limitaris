#!/bin/sh
set -eu

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
uv build --out-dir "$scratch/dist"
uv venv --python 3.13 "$scratch/venv"
uv pip install --offline --python "$scratch/venv/bin/python" "$scratch"/dist/*.whl
cd "$scratch"
expected=$("$scratch/venv/bin/python" -c 'from importlib.metadata import version; print("limitaris", version("limitaris"))')
"$scratch/venv/bin/limitaris" --version >out 2>err
test "$(cat out)" = "$expected"
test ! -s err
"$scratch/venv/bin/python" -m limitaris.interfaces.cli --version >out 2>err
test "$(cat out)" = "$expected"
test ! -s err
"$scratch/venv/bin/limitaris" --help >out 2>err
grep -q '^usage: limitaris' out
test ! -s err
"$scratch/venv/bin/python" -c 'from importlib.util import find_spec; import limitaris.core; assert find_spec("mcp") is None'
