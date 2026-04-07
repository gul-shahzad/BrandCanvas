.PHONY: help run format lint test clean install dev

help:
	@echo "Available commands:"
	@echo "  make install  - Install dependencies"
	@echo "  make run      - Run the backend and frontend"
	@echo "  make dev      - Run backend (hot-reload) and frontend (dev mode)"
	@echo "  make format   - Format code using ruff"
	@echo "  make lint     - Lint code using ruff"
	@echo "  make test     - Run tests using pytest"
	@echo "  make clean    - Remove cache files"

install:
	uv sync && cd frontend && npm install

auth:
	gcloud auth login --update-adc

run:
	@echo "Starting backend and frontend..."
	@trap 'kill $$(jobs -p)' EXIT; \
	uv run uvicorn backend.main:app --host 0.0.0.0 --port 8000 & \
	(cd frontend && npm run dev)

dev:
	@echo "Starting backend and frontend in development mode..."
	@trap 'kill $$(jobs -p)' EXIT; \
	uv run uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000 & \
	(cd frontend && npm run dev)

format:
	uv run ruff format .

lint:
	uv run ruff check .

test:
	uv run python -m pytest -v tests/

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type f -name ".coverage" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
