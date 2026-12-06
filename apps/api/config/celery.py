"""Celery application for LifeLink AI background jobs.

Workers are optional for core local development: when ``CELERY_TASK_ALWAYS_EAGER``
is enabled (default in dev/test) notification delivery runs inline.
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("lifelink")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):  # pragma: no cover - operational helper
    print(f"Celery request: {self.request!r}")
