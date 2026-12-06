"""Forecast snapshots are clearly labelled; synthetic data never masquerades as live."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import UUIDModel


class ForecastSnapshot(UUIDModel):
    region = models.CharField(max_length=100, db_index=True)
    component = models.CharField(max_length=30)
    horizon_days = models.PositiveSmallIntegerField(default=14)
    model_version = models.CharField(max_length=60, default=settings.FORECAST_MODEL_VERSION)
    trained_until = models.DateField()
    generated_at = models.DateTimeField(auto_now_add=True, db_index=True)
    metrics = models.JSONField(default=dict)
    series = models.JSONField(default=list)
    summary = models.JSONField(default=dict)
    is_synthetic = models.BooleanField(default=True)
    notes = models.CharField(max_length=400, blank=True)

    class Meta:
        ordering = ["-generated_at"]
        indexes = [models.Index(fields=["region", "component", "generated_at"])]
