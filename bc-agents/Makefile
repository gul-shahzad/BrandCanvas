.PHONY: help install run format lint check

include .env
export

help:
	@echo "Available commands for Brand Aligner Agent:"
	@echo "  make install  - Install dependencies using uv"
	@echo "  make run      - Run the agent's web UI"
	@echo "  make format   - Format code using ruff"
	@echo "  make lint     - Lint code using ruff"
	@echo "  make check    - Run linting and formatting checks"

install:
	uv pip install -e .[dev]

run:
	uv run adk web --log_level DEBUG --artifact_service_uri="gs://$(GCS_BUCKET_NAME)"

format:
	uv run ruff format .

lint:
	uv run ruff check .

check:
	uv run ruff check .
	uv run ruff format --check .
