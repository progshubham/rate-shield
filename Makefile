.PHONY: help install dev-install test test-unit test-integration lint format clean docker-up docker-down benchmark

PYTHON := python3
PIP := pip3

help:
	@echo "rate-shield — Distributed Rate Limiter"
	@echo ""
	@echo "Usage:"
	@echo "  make install          Install package"
	@echo "  make dev-install      Install with dev dependencies"
	@echo "  make test             Run all tests"
	@echo "  make test-unit        Run unit tests only"
	@echo "  make test-integration Run integration tests (requires Redis)"
	@echo "  make lint             Run linting"
	@echo "  make format           Auto-format code"
	@echo "  make clean            Remove build artifacts"
	@echo "  make docker-up        Start Redis via Docker Compose"
	@echo "  make docker-down      Stop Docker services"
	@echo "  make benchmark        Run performance benchmarks"

install:
	$(PIP) install -e .

dev-install:
	$(PIP) install -e ".[dev]"

test: docker-up
	$(PYTHON) -m pytest tests/ -v --tb=short

test-unit:
	$(PYTHON) -m pytest tests/unit/ -v --tb=short

test-integration: docker-up
	$(PYTHON) -m pytest tests/integration/ -v --tb=short

lint:
	$(PYTHON) -m flake8 rate_shield/ tests/ --max-line-length=100
	$(PYTHON) -m mypy rate_shield/ --ignore-missing-imports

format:
	$(PYTHON) -m black rate_shield/ tests/ examples/
	$(PYTHON) -m isort rate_shield/ tests/ examples/

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf build/ dist/ *.egg-info/ .pytest_cache/ .mypy_cache/

docker-up:
	docker-compose up -d redis
	@echo "Waiting for Redis..."
	@sleep 2

docker-down:
	docker-compose down

benchmark:
	$(PYTHON) -m pytest tests/ -v -k "bench" --benchmark-autosave

# Go targets
go-build:
	cd go && go build ./...

go-test:
	cd go && go test ./... -v

go-lint:
	cd go && golangci-lint run
