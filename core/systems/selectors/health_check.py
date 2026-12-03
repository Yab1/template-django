"""Read-only queries for process liveness, readiness, and diagnostic health."""

import logging

from django.conf import settings
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from core.systems.types import (
    ComponentStatus,
    OptionalComponentStatus,
    OverallStatus,
    SchemaStatus,
    SystemHealth,
    SystemHealthChecks,
    SystemHealthFlags,
    SystemLive,
    SystemReady,
    SystemReadyChecks,
)

logger = logging.getLogger(__name__)

_HEALTHCHECK_CACHE_KEY = "__systems_healthcheck__"
_BROKER_CONNECT_TIMEOUT_SEC = 3.0


def system_live_get() -> SystemLive:
    """Process is up. Does not touch Postgres, Redis, or other deps."""
    return SystemLive(status="ok", version=_app_version())


def system_ready_get() -> SystemReady:
    """
    Traffic readiness: database ping, migrations applied, cache (unless DummyCache).

    Celery broker and MinIO are diagnostic-only (see ``system_health_get``).
    """
    database = _check_database()
    schema = _check_schema() if database == "ok" else "error"
    cache_status = _check_cache()
    overall = _overall(database=database, schema=schema, cache=cache_status)
    result = SystemReady(
        status=overall,
        version=_app_version(),
        checks=SystemReadyChecks(
            database=database,
            schema=schema,
            cache=cache_status,
        ),
    )
    if overall == "unhealthy":
        logger.warning(
            "System ready check unhealthy: database=%s schema=%s cache=%s",
            database,
            schema,
            cache_status,
        )
    return result


def system_health_get() -> SystemHealth:
    """
    Same required probes as ready, plus Celery broker, MinIO, and a flags dump.

    Extra component ``error`` values are reported only; they do not change overall
    ``status`` or HTTP.
    """
    ready = system_ready_get()
    celery_broker = _check_celery_broker()
    minio = _check_minio()
    flags = _flags()
    return SystemHealth(
        status=ready.status,
        version=ready.version,
        env=flags.environment,
        checks=SystemHealthChecks(
            database=ready.checks.database,
            schema=ready.checks.schema,
            cache=ready.checks.cache,
            celery_broker=celery_broker,
            minio=minio,
        ),
        flags=flags,
    )


def _app_version() -> str:
    return str(getattr(settings, "APP_VERSION", "0.1.0"))


def _overall(
    *,
    database: ComponentStatus,
    schema: SchemaStatus,
    cache: OptionalComponentStatus,
) -> OverallStatus:
    if database != "ok":
        return "unhealthy"
    if schema != "ok":
        return "unhealthy"
    if cache == "error":
        return "unhealthy"
    return "ok"


def _check_database() -> ComponentStatus:
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return "error"
    return "ok"


def _check_schema() -> SchemaStatus:
    """Compare applied django_migrations rows to disk. Empty plan → current."""
    try:
        executor = MigrationExecutor(connection)
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    except Exception:
        return "error"
    return "outdated" if plan else "ok"


def _check_cache() -> OptionalComponentStatus:
    backend = ((settings.CACHES.get("default") or {}).get("BACKEND") or "").lower()
    if "dummycache" in backend or backend.endswith(".dummycache"):
        return "not_configured"
    try:
        cache.set(_HEALTHCHECK_CACHE_KEY, "1", timeout=10)
        if cache.get(_HEALTHCHECK_CACHE_KEY) != "1":
            return "error"
        cache.delete(_HEALTHCHECK_CACHE_KEY)
    except Exception:
        return "error"
    return "ok"


def _check_celery_broker() -> OptionalComponentStatus:
    """
    Verify the Celery broker (RabbitMQ) accepts a connection.

    Skipped when ``CELERY_TASK_ALWAYS_EAGER`` is enabled (pytest) or the broker URL is unset.
    """
    if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
        return "not_configured"
    broker_url = (getattr(settings, "CELERY_BROKER_URL", None) or "").strip()
    if not broker_url:
        return "not_configured"
    try:
        from kombu import Connection

        with Connection(broker_url, connect_timeout=_BROKER_CONNECT_TIMEOUT_SEC) as conn:
            conn.ensure_connection(max_retries=1)
    except Exception:
        return "error"
    return "ok"


def _check_minio() -> OptionalComponentStatus:
    """
    When default storage is MinIO-backed, verify the MinIO client is usable.

    Returns ``not_configured`` when another storage backend is active.
    If the media bucket is missing and auto-create is enabled, attempts ``make_bucket``.
    """
    backend = (settings.STORAGES.get("default") or {}).get("BACKEND") or ""
    if "minio" not in backend.lower():
        return "not_configured"
    try:
        client = getattr(default_storage, "client", None)
        bucket_name = getattr(default_storage, "bucket_name", None)
        if client is None or not bucket_name:
            return "error"
        if client.bucket_exists(bucket_name):
            return "ok"
        auto_create = getattr(settings, "MINIO_STORAGE_AUTO_CREATE_MEDIA_BUCKET", False)
        if auto_create:
            try:
                client.make_bucket(bucket_name)
            except Exception:
                pass
            return "ok" if client.bucket_exists(bucket_name) else "error"
        return "ok"
    except Exception:
        return "error"


def _flags() -> SystemHealthFlags:
    cache_backend = (settings.CACHES.get("default") or {}).get("BACKEND") or ""
    channel_backend = (settings.CHANNEL_LAYERS.get("default") or {}).get("BACKEND") or ""
    storage_backend = (settings.STORAGES.get("default") or {}).get("BACKEND") or ""
    broker_url = (getattr(settings, "CELERY_BROKER_URL", None) or "").strip()
    return SystemHealthFlags(
        debug=bool(settings.DEBUG),
        environment=str(getattr(settings, "ENVIRONMENT", "development")),
        app_name=str(getattr(settings, "APP_NAME", "django-template")),
        auth_required=bool(getattr(settings, "AUTH_REQUIRED", True)),
        permissions=bool(getattr(settings, "PERMISSIONS_ENABLED", True)),
        rate_limit=bool(getattr(settings, "RATE_LIMIT_ENABLED", False)),
        swagger=bool(getattr(settings, "SWAGGER_ENABLED", True)),
        seed=bool(getattr(settings, "SEED_ENABLED", True)),
        files=bool(getattr(settings, "FILES_ENABLED", True)),
        mail=bool(getattr(settings, "MAIL_ENABLED", True)),
        cache_enabled=bool(getattr(settings, "CACHE_ENABLED", True)),
        storage_driver=str(getattr(settings, "STORAGE_DRIVER", "")),
        cache_backend=str(cache_backend),
        celery_eager=bool(getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False)),
        celery_broker_configured=bool(broker_url),
        minio_storage="minio" in str(storage_backend).lower(),
        cors=bool(getattr(settings, "CORS_ENABLED", False)),
        sentry=bool(getattr(settings, "SENTRY_DSN", "")),
        email_backend=str(getattr(settings, "EMAIL_BACKEND", "")),
        channels_backend=str(channel_backend),
    )
