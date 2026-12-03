import pytest

from core.systems.selectors.health_check import (
    system_health_get,
    system_live_get,
    system_ready_get,
)


@pytest.mark.django_db
class SystemLiveSelectorTests:
    def test_live_is_ok_without_deps(self):
        result = system_live_get()
        assert result.status == "ok"
        assert result.version


@pytest.mark.django_db
class SystemReadySelectorTests:
    def test_ready_ok_with_dummy_cache(self):
        result = system_ready_get()
        assert result.checks.database == "ok"
        assert result.checks.schema == "ok"
        assert result.checks.cache == "not_configured"
        assert result.status == "ok"

    def test_ready_unhealthy_when_database_errors(self, monkeypatch):
        monkeypatch.setattr(
            "core.systems.selectors.health_check._check_database",
            lambda: "error",
        )
        result = system_ready_get()
        assert result.status == "unhealthy"
        assert result.checks.database == "error"
        assert result.checks.schema == "error"


@pytest.mark.django_db
class SystemHealthSelectorTests:
    def test_health_includes_flags_and_extra_checks(self):
        result = system_health_get()
        assert result.status == "ok"
        assert result.env
        assert result.checks.celery_broker == "not_configured"
        assert result.checks.minio == "not_configured"
        assert result.flags.celery_eager is True
        assert result.flags.minio_storage is False
        assert result.flags.app_name
        assert result.flags.auth_required is True
        assert result.flags.permissions is True
        assert result.flags.rate_limit is False

    def test_extra_probe_error_does_not_fail_status(self, monkeypatch):
        monkeypatch.setattr(
            "core.systems.selectors.health_check._check_celery_broker",
            lambda: "error",
        )
        monkeypatch.setattr(
            "core.systems.selectors.health_check._check_minio",
            lambda: "error",
        )
        result = system_health_get()
        assert result.status == "ok"
        assert result.checks.celery_broker == "error"
        assert result.checks.minio == "error"
