"""Matching runs and explainable candidate rankings."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import UUIDModel


class MatchingRun(UUIDModel):
    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    request = models.ForeignKey("blood_requests.BloodRequest", on_delete=models.CASCADE, related_name="matching_runs")
    algorithm_version = models.CharField(max_length=40, default=settings.MATCHING_ALGORITHM_VERSION)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.COMPLETED)
    radius_km = models.PositiveSmallIntegerField(default=settings.DEFAULT_MATCH_RADIUS_KM)
    candidate_count = models.PositiveSmallIntegerField(default=0)
    parameters = models.JSONField(default=dict, blank=True)
    error_message = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="matching_runs"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class MatchingCandidate(UUIDModel):
    run = models.ForeignKey(MatchingRun, on_delete=models.CASCADE, related_name="candidates")
    donor = models.ForeignKey("donors.DonorProfile", on_delete=models.CASCADE, related_name="match_candidates")
    distance_km = models.DecimalField(max_digits=7, decimal_places=2)
    score = models.DecimalField(max_digits=5, decimal_places=2)
    rank = models.PositiveSmallIntegerField()
    explanation = models.JSONField(default=list)
    notified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["rank"]
        constraints = [
            models.UniqueConstraint(fields=["run", "donor"], name="uniq_run_donor"),
            models.UniqueConstraint(fields=["run", "rank"], name="uniq_run_rank"),
        ]
        indexes = [models.Index(fields=["donor", "created_at"])]
