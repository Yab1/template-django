"""
Notification module settings.
All env vars are optional — adapters skip gracefully when credentials are absent.
"""

from datetime import time

from config.env import env

MAIL_ENABLED = env.bool("DJANGO_MAIL_ENABLED", default=True)
NOTIFICATION_DISPATCH_ENABLED = env.bool("NOTIFICATION_DISPATCH_ENABLED", default=False)
NOTIFICATION_EMAIL_ENABLED = env.bool("NOTIFICATION_EMAIL_ENABLED", default=False)
NOTIFICATION_SMS_ENABLED = env.bool("NOTIFICATION_SMS_ENABLED", default=False)
NOTIFICATION_PUSH_ENABLED = env.bool("NOTIFICATION_PUSH_ENABLED", default=False)
NOTIFICATION_IN_APP_ENABLED = env.bool("NOTIFICATION_IN_APP_ENABLED", default=True)
NOTIFICATION_TELEGRAM_ENABLED = env.bool("NOTIFICATION_TELEGRAM_ENABLED", default=False)
NOTIFICATION_POLL_INTERVAL_SECONDS = env.int("NOTIFICATION_POLL_INTERVAL_SECONDS", default=15)
NOTIFICATION_BATCH_SIZE = env.int("NOTIFICATION_BATCH_SIZE", default=25)
NOTIFICATION_MAX_ATTEMPTS = env.int("NOTIFICATION_MAX_ATTEMPTS", default=5)

# How long a claimed row stays "sending" before another worker may reclaim it.
# Must exceed batch size x provider timeout (25 x 10 s by default).
NOTIFICATION_LOCK_SECONDS = env.int("NOTIFICATION_LOCK_SECONDS", default=300)

# SMS other than security waits for the end of this window, in TIME_ZONE. Empty turns it off.
_quiet_hours = env.str("NOTIFICATION_QUIET_HOURS", default="21:00-07:00").strip()
NOTIFICATION_QUIET_HOURS: tuple[time, time] | None = None
if _quiet_hours:
    _quiet_start, _quiet_end = _quiet_hours.split("-")
    NOTIFICATION_QUIET_HOURS = (time.fromisoformat(_quiet_start.strip()), time.fromisoformat(_quiet_end.strip()))

SMS_PROVIDER_URL = env.str("SMS_PROVIDER_URL", default="")
SMS_PROVIDER_TOKEN = env.str("SMS_PROVIDER_TOKEN", default="")
PUSH_PROVIDER_URL = env.str("PUSH_PROVIDER_URL", default="")
PUSH_PROVIDER_TOKEN = env.str("PUSH_PROVIDER_TOKEN", default="")

# ── AfroMessage (SMS) ──────────────────────────────────────────────────────────
AFRO_MESSAGE_ACCESS_TOKEN: str = env.str("AFRO_MESSAGE_ACCESS_TOKEN", default="")
AFRO_MESSAGE_BASE_URL: str = env.str("AFRO_MESSAGE_BASE_URL", default="https://api.afromessage.com/api/send")
AFRO_MESSAGE_IDENTIFIER_ID: str = env.str("AFRO_MESSAGE_IDENTIFIER_ID", default="")
AFRO_MESSAGE_SENDER_NAME: str = env.str("AFRO_MESSAGE_SENDER_NAME", default="")
AFRO_MESSAGE_CALLBACK_URL: str = env.str("AFRO_MESSAGE_CALLBACK_URL", default="")
# Delivery reports must carry ?secret=<this>; put it in AFRO_MESSAGE_CALLBACK_URL. Empty refuses every report.
AFRO_MESSAGE_CALLBACK_SECRET: str = env.str("AFRO_MESSAGE_CALLBACK_SECRET", default="")

# ── Twilio (SMS) ──────────────────────────────────────────────────────────────
TWILIO_ACCOUNT_SID: str = env.str("TWILIO_ACCOUNT_SID", default="")
TWILIO_AUTH_TOKEN: str = env.str("TWILIO_AUTH_TOKEN", default="")
TWILIO_FROM_NUMBER: str = env.str("TWILIO_FROM_NUMBER", default="")
TWILIO_WEBHOOK_AUTH_TOKEN: str = env.str("TWILIO_WEBHOOK_AUTH_TOKEN", default=TWILIO_AUTH_TOKEN)

# ── FCM (Android push) ────────────────────────────────────────────────────────
# Legacy HTTP API — server key from Firebase console.
# Migrate to FCM v1 (service account JSON) when google-auth is added to deps.
FCM_SERVER_KEY: str = env.str("FCM_SERVER_KEY", default="")
# FCM v1 fields (future):
FCM_PROJECT_ID: str = env.str("FCM_PROJECT_ID", default="")
FCM_SERVICE_ACCOUNT_FILE: str = env.str("FCM_SERVICE_ACCOUNT_FILE", default="")

# ── APNs (iOS push) ───────────────────────────────────────────────────────────
# Requires uv add h2 (HTTP/2 support for httpx).
APNS_KEY_FILE: str = env.str("APNS_KEY_FILE", default="")
APNS_KEY_ID: str = env.str("APNS_KEY_ID", default="")
APNS_TEAM_ID: str = env.str("APNS_TEAM_ID", default="")
APNS_BUNDLE_ID: str = env.str("APNS_BUNDLE_ID", default="")
APNS_USE_SANDBOX: bool = env.bool("APNS_USE_SANDBOX", default=True)

# ── Email transport (Django EMAIL_* settings) ─────────────────────────────────
# DJANGO_EMAIL_BACKEND options:
#   console  → django.core.mail.backends.console.EmailBackend  (local dev)
#   smtp     → django.core.mail.backends.smtp.EmailBackend     (production SMTP)
#   ses      → django_ses.SESBackend                           (AWS SES, requires django-ses)
#   locmem   → django.core.mail.backends.locmem.EmailBackend   (tests — set in config/django/test.py)
EMAIL_BACKEND: str = env.str(
    "DJANGO_EMAIL_BACKEND",
    default="django.core.mail.backends.smtp.EmailBackend",
)
if not MAIL_ENABLED:
    EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
EMAIL_HOST: str = env.str("DJANGO_EMAIL_HOST", default=env.str("EMAIL_HOST", default="localhost"))
EMAIL_PORT: int = env.int("DJANGO_EMAIL_PORT", default=env.int("EMAIL_PORT", default=587))
EMAIL_USE_TLS: bool = env.bool("DJANGO_EMAIL_USE_TLS", default=env.bool("EMAIL_USE_TLS", default=True))
EMAIL_USE_SSL: bool = env.bool("DJANGO_EMAIL_USE_SSL", default=env.bool("EMAIL_USE_SSL", default=False))
EMAIL_HOST_USER: str = env.str("DJANGO_EMAIL_HOST_USER", default=env.str("EMAIL_HOST_USER", default=""))
EMAIL_HOST_PASSWORD: str = env.str("DJANGO_EMAIL_HOST_PASSWORD", default=env.str("EMAIL_HOST_PASSWORD", default=""))
EMAIL_TIMEOUT: int = env.int("DJANGO_EMAIL_TIMEOUT", default=10)
NOTIFICATION_EMAIL_FROM: str = env.str(
    "NOTIFICATION_EMAIL_FROM",
    default=env.str("DEFAULT_FROM_EMAIL", default="noreply@localhost"),
)
EMAIL_FROM_NAME: str = env.str("DJANGO_EMAIL_FROM_NAME", default="django-template")
DEFAULT_FROM_EMAIL: str = env.str(
    "DEFAULT_FROM_EMAIL",
    default=f"{EMAIL_FROM_NAME} <{NOTIFICATION_EMAIL_FROM}>" if EMAIL_FROM_NAME else NOTIFICATION_EMAIL_FROM,
)

# ── Telegram ─────────────────────────────────────────────────────────────────
# Bot token from @BotFather. Put the link in the message, not secrets.
TELEGRAM_BOT_TOKEN: str = env.str("TELEGRAM_BOT_TOKEN", default="")
TELEGRAM_PARSE_MODE: str = env.str("TELEGRAM_PARSE_MODE", default="HTML")

# ── WhatsApp ──────────────────────────────────────────────────────────────────
# Supported providers: "twilio" (sandbox/approved number) or "meta" (Cloud API).
WHATSAPP_PROVIDER: str = env.str("WHATSAPP_PROVIDER", default="twilio")
# Twilio WhatsApp — uses existing TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN
WHATSAPP_FROM_NUMBER: str = env.str("WHATSAPP_FROM_NUMBER", default="")
# Meta WhatsApp Cloud API
META_WHATSAPP_PHONE_NUMBER_ID: str = env.str("META_WHATSAPP_PHONE_NUMBER_ID", default="")
META_WHATSAPP_ACCESS_TOKEN: str = env.str("META_WHATSAPP_ACCESS_TOKEN", default="")

# ── Fax ───────────────────────────────────────────────────────────────────────
# Supported providers: "twilio"
FAX_PROVIDER: str = env.str("FAX_PROVIDER", default="twilio")
FAX_FROM_NUMBER: str = env.str("FAX_FROM_NUMBER", default="")

# ── Pager ─────────────────────────────────────────────────────────────────────
# Supported providers: "twilio_sms" (SMS-to-pager gateway)
PAGER_PROVIDER: str = env.str("PAGER_PROVIDER", default="twilio_sms")
PAGER_FROM_NUMBER: str = env.str("PAGER_FROM_NUMBER", default=TWILIO_FROM_NUMBER)

# ── Deep-link tokens (non-secure channel bodies: SMS, email, pager) ───────────
NOTIFICATION_DEEP_LINK_BASE_URL: str = env.str("NOTIFICATION_DEEP_LINK_BASE_URL", default="http://localhost:3000")
NOTIFICATION_DEEP_LINK_TOKEN_TTL_SECONDS: int = env.int("NOTIFICATION_DEEP_LINK_TOKEN_TTL_SECONDS", default=900)
