# ==============================================================================
# Testing
# ==============================================================================
.PHONY: test test-cov test-html test-xml test-fast test-app test-unit test-integration pytest

test: ## Run all tests
	$(call title,Running all tests)
	uv run python -m pytest

test-cov: ## Run tests with coverage report
	$(call title,Running tests with coverage)
	uv run python -m pytest --cov=core --cov-report=term-missing

test-html: ## Run tests with HTML coverage report
	uv run python -m pytest --cov=core --cov-report=html --cov-report=term-missing

test-xml: ## Run tests with XML coverage report
	uv run python -m pytest --cov=core --cov-report=xml --cov-report=term-missing

test-fast: ## Run tests without coverage
	uv run python -m pytest --no-cov

test-app: ## Run tests for one app (APP=users)
	@if [ -z "$(APP)" ]; then echo "Usage: make test-app APP=<app_name>"; exit 2; fi
	uv run python -m pytest core/$(APP)/tests/

test-unit: ## Run tests marked unit
	uv run python -m pytest -m unit

test-integration: ## Run tests marked integration
	uv run python -m pytest -m integration

pytest: test ## Alias for test
