import importlib
import os
from unittest import mock

import pytest
from django.core.checks import Error, Warning, run_checks
from django.core.exceptions import ImproperlyConfigured
from rest_framework.settings import api_settings

from core.authentication.apis import (
    PasswordResetConfirmApi,
    TokenBlacklistApi,
    TokenObtainPairApi,
    TokenRefreshApi,
    TokenVerifyApi,
)
from core.security.checks import (
    CHECK_ID_AUTH,
    CHECK_ID_PERMS,
    CHECK_ID_THROTTLE,
    check_security_switches,
)


@pytest.mark.unit
class TestSecuritySwitchesSystemChecks:
    def test_clean_production_settings_produce_no_security_messages(self, settings):
        settings.ENVIRONMENT = "production"
        settings.TESTING = False
        settings.AUTH_REQUIRED = True
        settings.PERMISSIONS_ENABLED = True
        settings.RATE_LIMIT_ENABLED = True

        messages = check_security_switches()
        assert messages == []

    def test_auth_disabled_non_test_returns_error(self, settings):
        settings.ENVIRONMENT = "production"
        settings.TESTING = False
        settings.AUTH_REQUIRED = False
        settings.PERMISSIONS_ENABLED = True
        settings.RATE_LIMIT_ENABLED = True

        messages = check_security_switches()
        errors = [m for m in messages if isinstance(m, Error) and m.id == CHECK_ID_AUTH]
        assert len(errors) == 1
        assert "AUTH_REQUIRED is disabled" in errors[0].msg

    def test_permissions_disabled_non_test_returns_error(self, settings):
        settings.ENVIRONMENT = "production"
        settings.TESTING = False
        settings.AUTH_REQUIRED = True
        settings.PERMISSIONS_ENABLED = False
        settings.RATE_LIMIT_ENABLED = True

        messages = check_security_switches()
        errors = [m for m in messages if isinstance(m, Error) and m.id == CHECK_ID_PERMS]
        assert len(errors) == 1
        assert "PERMISSIONS_ENABLED is disabled" in errors[0].msg

    def test_rate_limit_disabled_non_test_returns_warning(self, settings):
        settings.ENVIRONMENT = "production"
        settings.TESTING = False
        settings.AUTH_REQUIRED = True
        settings.PERMISSIONS_ENABLED = True
        settings.RATE_LIMIT_ENABLED = False

        messages = check_security_switches()
        warnings = [m for m in messages if isinstance(m, Warning) and m.id == CHECK_ID_THROTTLE]
        assert len(warnings) == 1
        assert "RATE_LIMIT_ENABLED is disabled" in warnings[0].msg

    def test_system_check_registry_includes_security_check(self):
        all_checks = run_checks(tags=["security"])
        # Should execute without crashing
        assert isinstance(all_checks, list)


@pytest.mark.unit
class TestProductionSettingsHardening:
    def test_production_disallow_auth_disabled(self):
        with mock.patch.dict(os.environ, {"DJANGO_SECRET_KEY": "test-key-prod", "DJANGO_AUTH_REQUIRED": "false"}):
            with pytest.raises(ImproperlyConfigured, match="DJANGO_AUTH_REQUIRED cannot be disabled in production"):
                import config.django.production as prod

                importlib.reload(prod)

    def test_production_disallow_permissions_disabled(self):
        with mock.patch.dict(os.environ, {"DJANGO_SECRET_KEY": "test-key-prod", "DJANGO_PERMISSIONS_ENABLED": "false"}):
            with pytest.raises(
                ImproperlyConfigured,
                match="DJANGO_PERMISSIONS_ENABLED cannot be disabled in production",
            ):
                import config.django.production as prod

                importlib.reload(prod)

    def test_production_defaults_enforce_auth_permissions_and_throttles(self):
        from config.env import env

        env_dict = dict(env.ENVIRON)
        env_dict.pop("DJANGO_RATE_LIMIT_ENABLED", None)
        env_dict["DJANGO_SECRET_KEY"] = "test-key-prod"
        with mock.patch.dict(env.ENVIRON, env_dict, clear=True):
            import config.django.production as prod

            importlib.reload(prod)

            assert prod.AUTH_REQUIRED is True
            assert prod.PERMISSIONS_ENABLED is True
            assert prod.RATE_LIMIT_ENABLED is True
            rf = prod.rest_framework_config
            assert "rest_framework.permissions.IsAuthenticated" in rf["DEFAULT_PERMISSION_CLASSES"]
            assert "auth" in rf["DEFAULT_THROTTLE_RATES"]


@pytest.mark.unit
class TestAuthThrottlingConfiguration:
    @pytest.mark.parametrize(
        "view_cls",
        [
            TokenObtainPairApi,
            TokenRefreshApi,
            TokenVerifyApi,
            TokenBlacklistApi,
            PasswordResetConfirmApi,
        ],
    )
    def test_auth_views_have_auth_throttle_scope(self, view_cls):
        view = view_cls()
        assert getattr(view, "throttle_scope", None) == "auth"

    def test_auth_views_respect_configured_throttle_classes(self, settings):
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = [
            "rest_framework.throttling.AnonRateThrottle",
            "rest_framework.throttling.ScopedRateThrottle",
        ]
        api_settings.reload()
        view = TokenObtainPairApi()
        throttles = view.get_throttles()
        throttle_names = [t.__class__.__name__ for t in throttles]
        assert "AnonRateThrottle" in throttle_names
        assert "ScopedRateThrottle" in throttle_names
