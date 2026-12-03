"""
System checks for security switches and production posture.
"""

from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Error, Tags, Warning, register

CHECK_ID_AUTH = "security.E001"
CHECK_ID_PERMS = "security.E002"
CHECK_ID_THROTTLE = "security.W001"


@register(Tags.security)
def check_security_switches(app_configs: Any = None, **kwargs: Any) -> list[CheckMessage]:
    """
    Ensure critical security flags are not accidentally disabled in non-test environments.
    """
    messages: list[CheckMessage] = []
    env_name = str(getattr(settings, "ENVIRONMENT", "development")).lower()
    is_test = env_name in ("test", "testing") or getattr(settings, "TESTING", False)

    auth_required = getattr(settings, "AUTH_REQUIRED", True)
    if not auth_required:
        if is_test:
            messages.append(
                Warning(
                    "AUTH_REQUIRED is disabled. All API endpoints default to AllowAny.",
                    hint="Set DJANGO_AUTH_REQUIRED=true in non-test environments.",
                    id=CHECK_ID_AUTH,
                ),
            )
        else:
            messages.append(
                Error(
                    "AUTH_REQUIRED is disabled in a non-test environment! All endpoints default to AllowAny.",
                    hint="Set DJANGO_AUTH_REQUIRED=true.",
                    id=CHECK_ID_AUTH,
                ),
            )

    permissions_enabled = getattr(settings, "PERMISSIONS_ENABLED", True)
    if not permissions_enabled:
        if is_test:
            messages.append(
                Warning(
                    "PERMISSIONS_ENABLED is disabled. PolicyPermission checks pass for all authenticated users.",
                    hint="Set DJANGO_PERMISSIONS_ENABLED=true in non-test environments.",
                    id=CHECK_ID_PERMS,
                ),
            )
        else:
            messages.append(
                Error(
                    "PERMISSIONS_ENABLED is disabled in a non-test environment! Permission gates are bypassed.",
                    hint="Set DJANGO_PERMISSIONS_ENABLED=true.",
                    id=CHECK_ID_PERMS,
                ),
            )

    rate_limit_enabled = getattr(settings, "RATE_LIMIT_ENABLED", False)
    if not rate_limit_enabled and not is_test:
        messages.append(
            Warning(
                "RATE_LIMIT_ENABLED is disabled. Authentication and API endpoints are vulnerable to brute-force.",
                hint="Set DJANGO_RATE_LIMIT_ENABLED=true.",
                id=CHECK_ID_THROTTLE,
            ),
        )

    return messages
