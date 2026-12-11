.PHONY: quality checks core-test package

quality: checks core-test package

checks:
	uv run --locked --extra mcp ruff format --check .
	uv run --locked --extra mcp ruff check .
	uv run --locked --extra mcp ty check src tests scripts
	uv run --locked --extra mcp lint-imports
	uv run --locked --extra mcp pytest --cov --cov-report=term-missing

core-test:
	sh scripts/check-core.sh

package:
	sh scripts/check-wheel.sh
