.PHONY: help install dev test lint type fmt build docker run clean

PYTHON ?= python3

help:
	@echo "Available targets:"
	@echo "  install      Install runtime dependencies."
	@echo "  dev          Install with dev extras for unit tests (no vector-store model stack)."
	@echo "  test         Run the test suite."
	@echo "  lint         Run ruff lint."
	@echo "  type         Run mypy."
	@echo "  fmt          Apply ruff formatting + import sorting."
	@echo "  build        Build wheel + sdist into dist/."
	@echo "  docker       Build the production Docker image."
	@echo "  run          Launch the dev server (arcs serve)."
	@echo "  web          Launch the React dev server."
	@echo "  clean        Remove build artefacts and caches."

install:
	$(PYTHON) -m pip install -e ".[langchain,chroma,ingest,server]"

dev:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check src tests

type:
	$(PYTHON) -m mypy src

fmt:
	$(PYTHON) -m ruff check --fix src tests
	$(PYTHON) -m ruff format src tests

build:
	$(PYTHON) -m build

docker:
	docker build -t arcs:latest -f Dockerfile .

run:
	$(PYTHON) -m arcs.cli serve

web:
	cd apps/web && npm install && npm run dev

clean:
	rm -rf build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache htmlcov
	find . -name __pycache__ -prune -exec rm -rf {} +
