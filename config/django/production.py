from django.core.exceptions import ImproperlyConfigured

from config.env import env

from .base import *  # noqa

DEBUG = env.bool("DJANGO_DEBUG", default=False)  # type: ignore

SECRET_KEY = env("DJANGO_SECRET_KEY")

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])  # type: ignore

# Security Hardening (G5): Enforce auth and permission gates in production
if not env.bool("DJANGO_AUTH_REQUIRED", default=True):
    raise ImproperlyConfigured("DJANGO_AUTH_REQUIRED cannot be disabled in production.")

if not env.bool("DJANGO_PERMISSIONS_ENABLED", default=True):
    raise ImproperlyConfigured("DJANGO_PERMISSIONS_ENABLED cannot be disabled in production.")

AUTH_REQUIRED = True
PERMISSIONS_ENABLED = True

# Rate limiting defaults to True in production
RATE_LIMIT_ENABLED = env.bool("DJANGO_RATE_LIMIT_ENABLED", default=True)
RATE_LIMIT_AUTH = env.int("DJANGO_RATE_LIMIT_AUTH", default=10)
RATE_LIMIT_WRITE = env.int("DJANGO_RATE_LIMIT_WRITE", default=120)
RATE_LIMIT_READ = env.int("DJANGO_RATE_LIMIT_READ", default=600)

# DATABASES comes from base.py (CONN_MAX_AGE, health checks, sslmode, connect_timeout).
# Do not replace the dict here — that used to drop those knobs in production.

CORS_ALLOW_ALL_ORIGINS = False
CORS_ORIGIN_WHITELIST = env.list("DJANGO_CORS_ORIGIN_WHITELIST", default=[])  # type: ignore
CORS_ALLOWED_ORIGINS = CORS_ORIGIN_WHITELIST

# Disable GraphiQL in production for security
ENABLE_GRAPHIQL = False

# REST Framework production settings
rest_framework_config = globals().get("REST_FRAMEWORK")
if isinstance(rest_framework_config, dict):
    # Ensure default permission is IsAuthenticated
    rest_framework_config["DEFAULT_PERMISSION_CLASSES"] = [
        "rest_framework.permissions.IsAuthenticated",
    ]
    # Disable Browsable API renderer in production (development only)
    if "DEFAULT_RENDERER_CLASSES" in rest_framework_config:
        rest_framework_config["DEFAULT_RENDERER_CLASSES"] = [
            cls for cls in rest_framework_config["DEFAULT_RENDERER_CLASSES"] if "BrowsableAPIRenderer" not in cls
        ]
    # Enforce throttles in production
    if RATE_LIMIT_ENABLED:
        rest_framework_config["DEFAULT_THROTTLE_CLASSES"] = [
            "rest_framework.throttling.AnonRateThrottle",
            "rest_framework.throttling.UserRateThrottle",
            "rest_framework.throttling.ScopedRateThrottle",
        ]
        rest_framework_config["DEFAULT_THROTTLE_RATES"] = {
            "anon": f"{RATE_LIMIT_AUTH}/min",
            "user": f"{RATE_LIMIT_READ}/min",
            "write": f"{RATE_LIMIT_WRITE}/min",
            "auth": f"{RATE_LIMIT_AUTH}/min",
        }

# Specimen app stays in INSTALLED_APPS for migrations; do not expose routes/admin.
COOKBOOK_ENABLED = env.bool("DJANGO_COOKBOOK_ENABLED", default=False)
