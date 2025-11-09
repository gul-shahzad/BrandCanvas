.PHONY: help install run dev format lint check

help:
	@echo "Available commands for MCP server:"
	@echo "  make install  - Install dependencies using uv"
	@echo "  make run      - Run the MCP server"
	@echo "  make dev      - Run the MCP server in development mode (with hot-reloading)"
	@echo "  make format   - Format code using ruff"
	@echo "  make lint     - Lint code using ruff"
	@echo "  make check    - Run linting and formatting checks"

install:
	uv pip install -e .[dev]

run:
	uv run uvicorn src.main:app --host 0.0.0.0 --port 8080

dev:
	uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8080

format:
	uv run ruff format .

lint:
	uv run ruff check .

check:
	uv run ruff check .
	uv run ruff format --check .
