# A2A-DRF Development Commands
# Install `just` to use this file: https://github.com/casey/just

# Default recipe to display help
default:
    @just --list

# =============================================================================
# Development Setup
# =============================================================================

# Install all dependencies for development
install:
    pip install -e ".[dev,all]"
    pre-commit install

# Update dependencies
update:
    pip install --upgrade -e ".[dev,all]"

# =============================================================================
# Testing
# =============================================================================

# Run all tests
test:
    pytest

# Run tests with coverage
test-cov:
    pytest --cov-report=term-missing --cov-report=html --cov=a2a_drf

# Run tests for a specific module
test-module MODULE:
    pytest tests/{{MODULE}} -v

# Run only unit tests
test-unit:
    pytest tests/unit -v

# Run only integration tests
test-integration:
    pytest tests/integration -v -m integration

# Run only e2e tests
test-e2e:
    pytest tests/e2e -v -m e2e

# =============================================================================
# Code Quality
# =============================================================================

# Run all code quality checks
lint: format-check ruff mypy

# Format code with ruff
format:
    ruff format .

# Check formatting
format-check:
    ruff format --check .

# Run ruff linter
ruff:
    ruff check . --fix

# Run mypy type checker
mypy:
    mypy src/a2a_drf

# Run pre-commit hooks
pre-commit:
    pre-commit run --all-files

# =============================================================================
# Django Commands
# =============================================================================

# Run Django migrations
migrate:
    cd examples/demo && python manage.py migrate

# Create Django migrations
makemigrations:
    cd examples/demo && python manage.py makemigrations

# Run Django development server
serve:
    cd examples/demo && python manage.py runserver 0.0.0.0:8000

# Create superuser
createsuperuser:
    cd examples/demo && python manage.py createsuperuser

# Django shell
shell:
    cd examples/demo && python manage.py shell

# =============================================================================
# Celery Commands
# =============================================================================

# Run Celery worker
celery-worker:
    cd examples/demo && celery -A demo worker --loglevel=info --concurrency=4

# Run Celery beat (scheduler)
celery-beat:
    cd examples/demo && celery -A demo beat --loglevel=info

# Monitor Celery with Flower (install flower first)
celery-flower:
    cd examples/demo && celery -A demo flower

# =============================================================================
# Docker Commands
# =============================================================================

# Build Docker image
docker-build:
    docker build -t a2a-drf:latest .

# Run development environment with Docker Compose
docker-dev:
    docker-compose --profile dev up

# Run production-like environment
docker-prod:
    docker-compose --profile production up

# Run with Celery workers
docker-celery:
    docker-compose --profile celery up

# Run full stack (all services)
docker-full:
    docker-compose --profile full up

# Stop all Docker containers
docker-down:
    docker-compose down

# Clean Docker containers and volumes
docker-clean:
    docker-compose down -v
    docker system prune -f

# =============================================================================
# Documentation
# =============================================================================

# Serve documentation locally
docs-serve:
    mkdocs serve

# Build documentation
docs-build:
    mkdocs build

# Deploy documentation to GitHub Pages
docs-deploy:
    mkdocs gh-deploy

# =============================================================================
# Release
# =============================================================================

# Build package distribution
build:
    python -m build

# Check distribution
check-dist:
    twine check dist/*

# Upload to PyPI (requires credentials)
upload-pypi:
    twine upload dist/*

# Upload to Test PyPI
upload-test:
    twine upload --repository testpypi dist/*

# Clean build artifacts
clean:
    rm -rf build/ dist/ *.egg-info/ .pytest_cache/ .mypy_cache/ htmlcov/
    find . -type d -name __pycache__ -exec rm -rf {} +
    find . -type f -name "*.pyc" -delete

# =============================================================================
# All-in-one Commands
# =============================================================================

# Run all checks (format, lint, type check, test)
check: format lint test

# Full development reset (clean, install, migrate)
reset: clean install migrate
