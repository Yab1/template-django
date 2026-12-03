from config.env import env

"""
Session and CSRF cookie flags. Domain vars match .env.example.
Empty domain means the browser scopes the cookie to the current host.
"""

SESSION_COOKIE_AGE = env.int("DJANGO_SESSION_COOKIE_AGE", default=86400)
SESSION_COOKIE_HTTPONLY = env.bool("DJANGO_SESSION_COOKIE_HTTPONLY", default=True)
SESSION_COOKIE_NAME = env("DJANGO_SESSION_COOKIE_NAME", default="sessionid")
SESSION_COOKIE_SAMESITE = env("DJANGO_SESSION_COOKIE_SAMESITE", default="Lax")
SESSION_COOKIE_SECURE = env.bool("DJANGO_SESSION_COOKIE_SECURE", default=False)

CSRF_USE_SESSIONS = env.bool("DJANGO_CSRF_USE_SESSIONS", default=True)
CSRF_COOKIE_SECURE = env.bool("DJANGO_CSRF_COOKIE_SECURE", default=False)

_csrf_domain = env.str("DJANGO_CSRF_COOKIE_DOMAIN", default="").strip()
if _csrf_domain:
    CSRF_COOKIE_DOMAIN = _csrf_domain

_session_domain = env.str("DJANGO_SESSION_COOKIE_DOMAIN", default="").strip()
if _session_domain:
    SESSION_COOKIE_DOMAIN = _session_domain
