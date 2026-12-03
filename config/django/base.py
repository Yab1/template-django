import os

from config.env import APPS_DIR, BASE_DIR, env

env.read_env(os.path.join(BASE_DIR, ".env"))

SECRET_KEY = env("DJANGO_SECRET_KEY")

DEBUG = env.bool("DJANGO_DEBUG", default=True)  # type: ignore

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])  # pyright: ignore[reportArgumentType]

CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])  # pyright: ignore[reportArgumentType]

# Application definition
LOCAL_APPS = [
    "core.common.apps.CommonConfig",
    "core.users.apps.UsersConfig",
    "core.security.apps.SecurityConfig",
    "core.authentication.apps.AuthenticationConfig",
    "core.systems.apps.SystemsConfig",
    "core.notifications.apps.NotificationsConfig",
    "core.files.apps.FilesConfig",
    "core.cookbook.apps.CookbookConfig",
]

THIRD_PARTY_APPS: list[str] = [
    "corsheaders",
    "drf_spectacular",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "django_celery_beat",
    "django_celery_results",
    "django_extensions",
    "guardian",
]
INSTALLED_APPS: list[str] = [
    "daphne",
    "channels",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    *THIRD_PARTY_APPS,
    *LOCAL_APPS,
]


MIDDLEWARE: list[str] = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(APPS_DIR, "templates")],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env.str("DJANGO_DB_NAME"),
        "USER": env.str("DJANGO_DB_USER"),
        "PASSWORD": env.str("DJANGO_DB_PASSWORD"),
        "HOST": env.str("DJANGO_DB_HOST"),
        "PORT": env.str("DJANGO_DB_PORT"),
        # Connection persistence is env-tunable but defaults OFF. Raise this
        # once a pooler (pgbouncer) fronts Postgres or max_connections is sized for it.
        "CONN_MAX_AGE": env.int("DJANGO_DB_CONN_MAX_AGE", default=0),
        "CONN_HEALTH_CHECKS": env.bool("DJANGO_DB_CONN_HEALTH_CHECKS", default=False),
        "OPTIONS": {
            "connect_timeout": env.int("DJANGO_DB_CONNECT_TIMEOUT", default=10),
            "sslmode": env.str("DJANGO_DB_SSLMODE", default="disable"),
            "application_name": env.str("DJANGO_APP_NAME", default="django-template"),
        },
    },
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {
            "min_length": 6,
        },
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "core.users.validators.PwnedPasswordValidator",
        "OPTIONS": {
            "min_pwned_count": 1,
            "timeout_seconds": 2.0,
        },
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
    {
        "NAME": "core.users.validators.PasswordComplexityValidator",
        "OPTIONS": {
            "max_length": 128,
        },
    },
    {
        "NAME": "core.users.validators.PasswordHistoryValidator",
        "OPTIONS": {
            "history_limit": 10,
        },
    },
]

AUTH_USER_MODEL = "users.User"

API_AUTH_TYPE = "JWT"

LANGUAGE_CODE = "en-us"

TIME_ZONE = env.str("DJANGO_TIME_ZONE", default="UTC")

USE_I18N = True

USE_L10N = True

USE_TZ = True

STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATIC_URL = "/static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTHENTICATION_BACKENDS = (
    "core.authentication.backends.EmailOrUsernameModelBackend",
    "django.contrib.auth.backends.ModelBackend",
    "guardian.backends.ObjectPermissionBackend",
)

ANONYMOUS_USER_NAME = None

from config.settings.app import *  # noqa
from config.settings.cache import *  # noqa
from config.settings.channels import *  # noqa
from config.settings.celery import *  # noqa
from config.settings.cors import *  # noqa
from config.settings.debug_toolbar.settings import *  # noqa
from config.settings.debug_toolbar.setup import DebugToolbarSetup  # noqa
from config.settings.silk.settings import *  # noqa
from config.settings.silk.setup import SilkSetup  # noqa
from config.settings.files_and_storages import *  # noqa
from config.settings.logging import *  # noqa
from config.settings.rest_framework import *  # noqa
from config.settings.sessions import *  # noqa
from config.settings.simple_jwt import *  # noqa
from config.settings.swagger import *  # noqa
from config.settings.sentry import *  # noqa
from config.settings.notifications import *  # noqa

if TRUSTED_PROXIES:  # noqa: F405
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True

if not CORS_ENABLED:  # noqa: F405
    MIDDLEWARE = [m for m in MIDDLEWARE if m != "corsheaders.middleware.CorsMiddleware"]

INSTALLED_APPS, MIDDLEWARE = DebugToolbarSetup.do_settings(INSTALLED_APPS, MIDDLEWARE)
INSTALLED_APPS, MIDDLEWARE = SilkSetup.do_settings(INSTALLED_APPS, MIDDLEWARE)
