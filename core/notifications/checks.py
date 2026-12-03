"""
System checks for notification delivery posture.

Warnings, said at startup (``manage.py check`` and every management command),
except dispatch switched off in production: that is an error, so management
commands such as ``migrate`` refuse to run until it is on.
"""

from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Error, Tags, Warning, register

CHECK_ID_DISPATCH = "notifications.W001"
CHECK_ID_DISPATCH_ERROR = "notifications.E001"
CHECK_ID_REPORT_SECRET = "notifications.W006"
CHECK_ID_EMAIL_OFF = "notifications.W002"
CHECK_ID_EMAIL_CONFIG = "notifications.W003"
CHECK_ID_SMS_OFF = "notifications.W004"
CHECK_ID_SMS_CONFIG = "notifications.W005"

DEPLOYED_ENVIRONMENTS = ("production", "prod", "staging")


def _is_local(value: str) -> bool:
    value = (value or "").lower()
    return "localhost" in value or value in ("127.0.0.1", "::1")


@register(Tags.compatibility)
def check_notification_switches(app_configs: Any = None, **kwargs: Any) -> list[CheckMessage]:
    env_name = str(getattr(settings, "ENVIRONMENT", "development")).lower()
    if env_name not in DEPLOYED_ENVIRONMENTS:
        return []

    messages: list[CheckMessage] = []

    if not getattr(settings, "NOTIFICATION_DISPATCH_ENABLED", False):
        production = env_name in ("production", "prod")
        messages.append(
            (Error if production else Warning)(
                "NOTIFICATION_DISPATCH_ENABLED is off: notifications are queued but never sent, "
                "on any channel, including in-app.",
                hint="Set NOTIFICATION_DISPATCH_ENABLED=true.",
                id=CHECK_ID_DISPATCH_ERROR if production else CHECK_ID_DISPATCH,
            ),
        )

    email_on = getattr(settings, "NOTIFICATION_EMAIL_ENABLED", False) and getattr(settings, "MAIL_ENABLED", True)
    if not email_on:
        messages.append(
            Warning(
                "Email notifications are off (NOTIFICATION_EMAIL_ENABLED or DJANGO_MAIL_ENABLED): "
                "email deliveries, including mandatory security emails, are skipped.",
                hint="Set NOTIFICATION_EMAIL_ENABLED=true and DJANGO_MAIL_ENABLED=true.",
                id=CHECK_ID_EMAIL_OFF,
            ),
        )
    else:
        problems = []
        if _is_local(getattr(settings, "DEFAULT_FROM_EMAIL", "")):
            problems.append("DEFAULT_FROM_EMAIL is a localhost address")
        if _is_local(getattr(settings, "EMAIL_HOST", "")) and "smtp" in getattr(settings, "EMAIL_BACKEND", ""):
            problems.append("DJANGO_EMAIL_HOST points at localhost")
        if problems:
            messages.append(
                Warning(
                    "Email is on but not configured for delivery: " + "; ".join(problems) + ".",
                    hint="Set DEFAULT_FROM_EMAIL (or NOTIFICATION_EMAIL_FROM) and DJANGO_EMAIL_HOST/PORT/credentials.",
                    id=CHECK_ID_EMAIL_CONFIG,
                ),
            )

    if not getattr(settings, "NOTIFICATION_SMS_ENABLED", False):
        messages.append(
            Warning(
                "SMS notifications are off (NOTIFICATION_SMS_ENABLED): SMS deliveries, such as "
                "installment reminders, are skipped.",
                hint="Set NOTIFICATION_SMS_ENABLED=true and AFRO_MESSAGE_ACCESS_TOKEN.",
                id=CHECK_ID_SMS_OFF,
            ),
        )
    else:
        afro_token = (getattr(settings, "AFRO_MESSAGE_ACCESS_TOKEN", "") or "").strip()
        sms_url = (getattr(settings, "SMS_PROVIDER_URL", "") or "").strip()
        if not afro_token and not sms_url:
            messages.append(
                Warning(
                    "NOTIFICATION_SMS_ENABLED is on but no SMS provider is configured: SMS deliveries are skipped.",
                    hint="Set AFRO_MESSAGE_ACCESS_TOKEN (and AFRO_MESSAGE_SENDER_NAME / AFRO_MESSAGE_IDENTIFIER_ID).",
                    id=CHECK_ID_SMS_CONFIG,
                ),
            )
        if afro_token and not (getattr(settings, "AFRO_MESSAGE_CALLBACK_SECRET", "") or "").strip():
            messages.append(
                Warning(
                    "AFRO_MESSAGE_CALLBACK_SECRET is empty: AfroMessage delivery reports are refused, "
                    "so no SMS is ever marked delivered or undelivered.",
                    hint="Set AFRO_MESSAGE_CALLBACK_SECRET, and AFRO_MESSAGE_CALLBACK_URL to "
                    "<api>/api/v1/notifications/providers/afromessage/dlr/?secret=<that secret>.",
                    id=CHECK_ID_REPORT_SECRET,
                ),
            )

    return messages
