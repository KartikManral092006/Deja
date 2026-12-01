SEED ?= 0

.PHONY: install format lint typecheck test check generate web-install web-check web-types site serve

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

web-install:
	npm --prefix web ci

web-check:
	npm --prefix web run check

web-types:
	uv run python scripts/console_schema.py
	npm --prefix web run types

site:
	npm --prefix web run build
	uv run deja console --split eval --seed 101 --seed 102 --seed 103

serve:
	python3 -m http.server 8000 --bind 127.0.0.1 --directory site
