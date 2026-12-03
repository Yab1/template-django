import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
class SystemProbeApiTests:
    def setup_method(self):
        self.client = APIClient()

    def test_live_200_slash_and_no_slash(self):
        for path in ("/live", "/live/"):
            response = self.client.get(path)
            assert response.status_code == 200
            body = response.json()
            assert body["status"] == "success"
            assert body["result"]["status"] == "ok"
            assert body["result"]["version"]

    def test_ready_200_required_checks_only(self):
        response = self.client.get("/ready")
        assert response.status_code == 200
        result = response.json()["result"]
        assert result["status"] == "ok"
        assert result["checks"]["database"] == "ok"
        assert result["checks"]["schema"] == "ok"
        assert result["checks"]["cache"] == "not_configured"
        assert "celery_broker" not in result["checks"]
        assert "minio" not in result["checks"]
        assert "flags" not in result

    def test_health_200_includes_flags_and_extra_checks(self):
        response = self.client.get("/health")
        assert response.status_code == 200
        result = response.json()["result"]
        assert result["status"] == "ok"
        assert result["checks"]["database"] == "ok"
        assert result["checks"]["celery_broker"] == "not_configured"
        assert result["checks"]["minio"] == "not_configured"
        assert isinstance(result["flags"], dict)
        assert "environment" in result["flags"]
        assert "auth_required" in result["flags"]
        assert "storage_driver" in result["flags"]
        assert "kafka" not in result["flags"]

    def test_ready_503_when_database_down(self, monkeypatch):
        monkeypatch.setattr(
            "core.systems.selectors.health_check._check_database",
            lambda: "error",
        )
        response = self.client.get("/ready")
        assert response.status_code == 503
        body = response.json()
        assert body["status"] == "error"
        assert body["result"]["status"] == "unhealthy"
        assert body["result"]["checks"]["database"] == "error"
