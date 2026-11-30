SEED ?= 0

.PHONY: install format lint typecheck test check generate

install:
	uv sync

format:
	uv run ruff format .
	uv run ruff check --fix .

lint:
	uv run ruff format --check .
	uv run ruff check .

typecheck:
	uv run mypy

test:
	uv run pytest

check: lint typecheck test

generate:
	uv run deja generate --seed $(SEED)
