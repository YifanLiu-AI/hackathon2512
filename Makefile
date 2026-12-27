.PHONY: sync lint format test check run run-cli doctor docker-build docker-run release-bundle

sync:
	uv sync --locked

lint:
	uv run --locked ruff check main.py src tests scripts

format:
	uv run --locked ruff format src/argus/folder.py tests/test_folder.py src/argus/inspector.py src/argus/runtime.py tests/test_inspect.py tests/test_markdown.py tests/test_bundles.py scripts/release_bundle.py

test:
	uv run --locked python -m pytest -q

check: lint test

run:
	uv run --locked argus-inspect --help

run-cli:
	uv run --locked argus-inspect --inspect examples/response.md --strict

doctor:
	uv run --locked argus-inspect --doctor

docker-build:
	docker compose build argus

docker-run:
	docker compose run --rm argus

release-bundle:
	uv run --locked python scripts/release_bundle.py
