"""Development settings: SQLite + in-memory channels + eager Celery by default."""
from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
DEV_EXPOSE_VERIFICATION_TOKENS = True


# Local development security overrides
SECURE_SSL_REDIRECT = False

SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
REFRESH_COOKIE_SECURE = False

SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
REFRESH_COOKIE_SAMESITE = "Lax"
