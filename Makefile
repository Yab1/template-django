# ==============================================================================
# Project Setup
# ==============================================================================

PROJECT_NAME := django_template
PYTHON       := uv run python
_APP_PORT_FROM_ENV := $(shell sed -n 's/^DJANGO_APP_PORT=//p' .env 2>/dev/null | tr -d '"[:space:]' | head -n1)
DJANGO_APP_PORT ?= $(if $(_APP_PORT_FROM_ENV),$(_APP_PORT_FROM_ENV),8000)
MANAGE       := $(PYTHON) manage.py
COLOR_RESET  := \033[0m
COLOR_BLUE   := \033[1;34m
COLOR_GREEN  := \033[1;32m
COLOR_YELLOW := \033[1;33m

define title
	@echo "$(COLOR_BLUE)==>$(COLOR_RESET) $(1)"
endef

define ok
	@echo "$(COLOR_GREEN)✔$(COLOR_RESET) $(1)"
endef

.PHONY: help
help:
	@echo ""
	@echo "$(COLOR_YELLOW)Available commands:$(COLOR_RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	awk 'BEGIN {FS = ":.*?## "}; {printf "  $(COLOR_GREEN)%-25s$(COLOR_RESET) %s\n", $$1, $$2}'
	@echo ""

.PHONY: install precommit update

install: ## Install dependencies with uv
	$(call title,Installing dependencies with uv)
	@bash ./scripts/install.sh
	$(call ok,Dependencies installed)

precommit: install-hooks ## Install pre-commit hooks
	$(call title,Setting up pre-commit)
	uv run --extra dev pre-commit install-hooks
	$(call ok,Pre-commit hooks installed)

update: install migrate precommit ## Install, migrate, and install hooks
	$(call ok,Project updated)

include makefiles/Makefile.git.mk
include makefiles/Makefile.django.mk
include makefiles/Makefile.dev.mk
include makefiles/Makefile.celery.mk
include makefiles/Makefile.misc.mk
include makefiles/Makefile.testing.mk
include deploy/Makefile

.PHONY: infra-up infra-up-core infra-up-scanning infra-down deploy-seed

infra-up-core: ## Start Postgres, Redis, and RabbitMQ
	@$(MAKE) -C infra up-core

infra-up: ## Start Postgres, Redis, RabbitMQ, Mailpit, and MinIO
	@$(MAKE) -C infra up

infra-up-scanning: ## Start infra plus ClamAV
	@$(MAKE) -C infra up-scanning

infra-down: ## Stop infra
	@$(MAKE) -C infra down

deploy-seed: ## Run load_superusers, seed_roles, and notification templates
	@$(MAKE) -C . -f deploy/Makefile seed
