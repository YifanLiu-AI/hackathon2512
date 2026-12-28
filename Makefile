.PHONY: sync sync-agent lint format test check run run-cli doctor docker-build docker-run release-bundle

sync:
	uv sync --locked

sync-agent:
	uv sync --locked --extra agent

lint:
	uv run --locked ruff check main.py src tests scripts

format:
	uv run --locked ruff format src/argus/runtime.py src/argus/demo.py src/argus/agents/smart_router.py src/argus/agents/code_agent/agent.py tests/test_agent.py tests/test_bundles.py scripts/release_bundle.py

test:
	uv run --locked python -m pytest -q

check: lint test

run:
	uv run --locked argus --help

run-cli:
	uv run --locked argus --demo

doctor:
	uv run --locked --extra agent argus --doctor

docker-build:
	docker compose build argus

docker-run:
	docker compose run --rm argus

release-bundle:
	uv run --locked python scripts/release_bundle.py
