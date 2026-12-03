# ==============================================================================
# Django Management
# ==============================================================================
.PHONY: run migrate makemigrate dry-migrate shell superuser collectstatic flush django-check migrations schema

run: ## Run Django server
	$(call title,Running server on DJANGO_APP_PORT $(DJANGO_APP_PORT))
	$(MANAGE) runserver $(DJANGO_APP_PORT)

shell: ## Open Django shell
	$(MANAGE) shell

django-check: ## Run Django system checks
	$(MANAGE) check

migrations: ## Create migrations
	$(MANAGE) makemigrations

migrate: ## Apply migrations
	$(MANAGE) migrate

makemigrate: ## Create and apply migrations
	$(MANAGE) makemigrations
	$(MANAGE) migrate

dry-migrate: ## Dry run migrations
	$(MANAGE) makemigrations --dry-run 2>&1 | head -20

flush: ## Flush database
	$(MANAGE) flush --noinput

superuser: ## Create superuser
	$(MANAGE) createsuperuser

collectstatic: ## Collect static files
	$(MANAGE) collectstatic --noinput

schema: ## Write OpenAPI schema to schema.yml
	$(MANAGE) spectacular --color --file schema.yml
