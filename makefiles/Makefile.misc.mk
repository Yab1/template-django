# ==============================================================================
# Git hooks (pre-push: block direct push to main)
# ==============================================================================
.PHONY: install-hooks

install-hooks: ## Use repo .githooks (pre-push blocks push to main)
	$(call title,Configuring Git hooks path)
	git config core.hooksPath .githooks
	@chmod +x .githooks/pre-push .githooks/pre-commit
	$(call ok,Git will use .githooks/)

# ==============================================================================
# Dependency audit
# ==============================================================================
.PHONY: audit

audit: ## Check dependencies for known vulnerabilities
	$(call title,Auditing dependencies)
	uv run --extra dev pip-audit
	$(call ok,No known vulnerabilities found)

# ==============================================================================
# Miscellaneous
# ==============================================================================
.PHONY: clean-migrations format lint lint-check

clean-migrations: ## Remove migration files
	find core -path "*/migrations/*.py" -not -name "__init__.py" -delete
	find core -path "*/migrations/*.pyc" -delete
	$(call ok,Migrations cleaned)

format: ## Format code with ruff
	$(call title,Formatting code)
	uv run --extra dev ruff format .
	$(call ok,Code formatted)

lint: format ## Format and lint
	$(call title,Running linters)
	uv run --extra dev ruff check . --fix
	uv run --extra dev pre-commit run --all-files check-yaml
	uv run --extra dev pre-commit run --all-files check-added-large-files
	$(call ok,Linting complete)

lint-check: ## Lint without writing
	$(call title,Checking lint)
	uv run --extra dev ruff format --check .
	uv run --extra dev ruff check --no-fix .
	uv run --extra dev pre-commit run --all-files check-yaml
	uv run --extra dev pre-commit run --all-files check-added-large-files
	$(call ok,Lint check passed)
