"""Development settings: SQLite + in-memory channels + eager Celery by default."""
from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
DEV_EXPOSE_VERIFICATION_TOKENS = True
