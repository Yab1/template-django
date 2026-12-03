# Infra

Third-party services for local and deployed runs. App code stays under `core/` and `config/`. This folder owns Postgres, Redis, RabbitMQ, Mailpit, MinIO, and optional ClamAV.

## Layout

| File | Role |
|------|------|
| `compose.yml` | Shared project name and `django_template` network |
| `compose.postgres.yml` | Postgres 18 |
| `compose.redis.yml` | Redis (cache and Channels; not Celery) |
| `compose.rabbitmq.yml` | RabbitMQ and the management UI (Celery broker) |
| `compose.mailpit.yml` | Mailpit (SMTP and UI) |
| `compose.minio.yml` | MinIO (create buckets in the console) |
| `compose.clamav.yml` | ClamAV (`profile: scanning`; `make up-scanning`) |
| `.env.example` | Defaults (copy to `.env`) |
| `Jenkinsfile` | Jenkins: Checkout, env, deploy |
| `scripts/config.sh` | Jenkins env path (`JENKINS_ENV_FILE`) |
| `scripts/deploy.sh` | `make up` and a health wait |

`make up` starts Postgres, Redis, RabbitMQ, Mailpit, and MinIO. ClamAV stays off until `make up-scanning`.

## Usage

```bash
cd infra
cp .env.example .env
make up
make logs s=rabbitmq
make down
make reset
```

From the repo root: `make infra-up` and `make infra-down`.

| Service | Host | Started by |
|---------|------|------------|
| Postgres | `localhost:${POSTGRES_PORT}` | `make up` |
| Redis | `localhost:${REDIS_PORT}` | `make up` |
| RabbitMQ AMQP | `localhost:${RABBITMQ_PORT}` | `make up` |
| RabbitMQ UI | `http://localhost:${RABBITMQ_MANAGEMENT_PORT}` | `make up` |
| Mailpit UI / SMTP | `${MAILPIT_UI_PORT}` / `${MAILPIT_SMTP_PORT}` | `make up` |
| MinIO | `${MINIO_API_PORT}` / console `${MINIO_CONSOLE_PORT}` | `make up` |
| ClamAV | `${CLAMAV_PORT}` | `make up-scanning` |

If 5432, 5672, 6379, 9000, or 15672 are already taken, remap the host ports in `infra/.env`.

App `.env` uses the same names:

- `DJANGO_DB_*` matches `POSTGRES_*`. Host is `localhost` on the machine and `postgres` inside Docker.
- `RABBITMQ_USER`, `RABBITMQ_PASSWORD`, and `RABBITMQ_VHOST` match infra. Leave `CELERY_BROKER_URL` empty unless you need an override.
- `DJANGO_CACHE_REDIS_URL` uses Redis DB `/1`. `DJANGO_CHANNEL_REDIS_URL` uses `/2`.
- SMTP: `DJANGO_EMAIL_HOST=localhost`, `DJANGO_EMAIL_PORT=1025`.
- MinIO: create `django-template-media` and `django-template-static` in the console once.

## Jenkins

Job: `infra/Jenkinsfile`. The agent needs Docker and Compose. Run this job before `deploy/Jenkinsfile`.

Put the host env at the path in `scripts/config.sh`. The pipeline copies that file to `infra/.env` before compose starts.
