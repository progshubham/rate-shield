# Contributing to rate-shield

Thank you for your interest in contributing!

## Getting Started

```bash
git clone https://github.com/progshubham/rate-shield.git
cd rate-shield
pip install -e ".[dev]"
docker-compose up -d redis
```

## Running Tests

```bash
make test-unit           # Fast — no Redis required
make test-integration    # Requires Redis
```

## Code Style

- **Python**: Black (line length 100) + isort
- **Go**: `gofmt`
- Run `make format` before submitting a PR

## Pull Request Guidelines

1. Fork and create a branch: `git checkout -b feature/my-feature`
2. Write tests for new functionality
3. Run `make test` and `make lint` — both must pass
4. Update README.md if adding user-facing features
5. Submit PR with a clear description

## Adding a New Algorithm

1. Create `rate_shield/algorithms/my_algorithm.py` extending `BaseAlgorithm`
2. Register in `rate_shield/algorithms/__init__.py`
3. Add unit tests in `tests/unit/test_algorithms.py`
4. Add integration tests in `tests/integration/`
5. Document in README.md

## Reporting Issues

Use [GitHub Issues](https://github.com/progshubham/rate-shield/issues).
Include:
- Python/Go version
- Redis version
- Minimal reproduction case
