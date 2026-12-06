"""Configuration package for LifeLink AI.

Importing the Celery application registers it as the default app so that
``shared_task`` decorators use the project configuration (eager mode in
development, Redis broker in production).
"""
from .celery import app as celery_app  # noqa: F401

__all__ = ("celery_app",)
