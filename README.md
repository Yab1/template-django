# Django App Template

This repository serves as a template for quickly setting up Django applications. It includes a variety of pre-configured features and tools to streamline development.

## Features

- **Settings from env**: `config/django/base.py` imports `config/settings/*`. Copy `.env.example` to `.env`. `DJANGO_*` for Django, integration names left as-is (`RABBITMQ_*`, `MINIO_*`, `SENTRY_DSN`, `CLAMAV_*`).
- **PostgreSQL, Redis, RabbitMQ**: cache on Redis DB `/1`, Channels on `/2`, Celery broker from `RABBITMQ_*` (or `CELERY_BROKER_URL`), results in the database.
- **JWT auth**: email or username login, refresh rotation, token blacklist, password history, complexity, and Have I Been Pwned check.
- **Permission catalog**: `core.security` codes on views (`authorization_action`). Roles are data. `DJANGO_PERMISSIONS_ENABLED` turns the catalog check on or off.
- **API envelope**: views return the inner payload. `EnvelopeJSONRenderer` wraps 2xx. OpenAPI via drf-spectacular at `/docs/`, `/schema/`, `/redoc/` (admin session).
- **Health**: `GET /live/`, `GET /ready/`, `GET /health/` outside `/api/v1/`.
- **Files**: upload slots (`resource` + `field`), storage driver `local` | `minio` | `s3` | `gcs`, optional ClamAV.
- **Notifications**: inbox, email, in-app websocket, templates, preferences. SMS, push, and Telegram stay off until their env vars are set.
- **Cookbook specimen**: `core.cookbook` shows the service / selector / API split. `DJANGO_COOKBOOK_ENABLED` hides routes and admin in production.
- **Idempotency and response cache**: `@idempotent` and `@cache_api_response` in `core.api`.


## Getting Started

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose.
- [uv](https://docs.astral.sh/uv/) and Python 3.12+.

### Local setup

```bash
cp .env.example .env
cp infra/.env.example infra/.env
make infra-up
make install
make makemigrate
make run
```

API: `http://localhost:8000/api/v1/`. Probes: `/live/`, `/ready/`, `/health/`. Docs: `/docs/` (admin session).

`make dev` runs the web process, the Celery worker, and beat together.

### Deploy

Infra and the app image are separate. See `infra/README.md` and `deploy/README.md`.

```bash
make infra-up
# write deploy/.env (hostnames postgres, redis, rabbitmq, minio)
make deploy
make deploy-seed
```

## Usage

- Use the Django admin interface for managing users and models.
- Access the API at `/api/v1/`. Probes: `/live/`, `/ready/`, `/health/`. Docs: `/docs/` (admin session).
- Generate the API schema with `make schema`.

## Contributing

Feel free to make improvements or add features! Please submit a pull request for any major changes.

## License

MIT. Copyright (c) 2024-2026 yeabsera. See [LICENSE](LICENSE).

The service and selector split is inspired by the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide). This repository is not their project.
