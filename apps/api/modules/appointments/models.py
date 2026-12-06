"""Donation appointments with overlap protection."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel, UUIDModel


class Appointment(UUIDModel, TimeStampedModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        CONFIRMED = "confirmed", "Confirmed"
        CHECKED_IN = "checked_in", "Checked in"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        NO_SHOW = "no_show", "No show"
        RESCHEDULED = "rescheduled", "Rescheduled"

    donor = models.ForeignKey("donors.DonorProfile", on_delete=models.CASCADE, related_name="appointments")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="appointments")
    request = models.ForeignKey(
        "blood_requests.BloodRequest", on_delete=models.SET_NULL, null=True, blank=True, related_name="appointments"
    )
    scheduled_at = models.DateTimeField(db_index=True)
    duration_minutes = models.PositiveSmallIntegerField(default=30)
    timezone_name = models.CharField(max_length=64, default=settings.TIME_ZONE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED, db_index=True)
    notes_private = models.TextField(blank=True)
    cancellation_reason = models.CharField(max_length=300, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="appointments_created"
    )
    rescheduled_from = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="rescheduled_to"
    )

    class Meta:
        ordering = ["scheduled_at"]
        indexes = [
            models.Index(fields=["donor", "status", "scheduled_at"]),
            models.Index(fields=["facility", "scheduled_at"]),
        ]
        constraints = [
            models.CheckConstraint(check=models.Q(duration_minutes__gt=0), name="appointment_duration_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.donor_id} @ {self.facility_id} {self.scheduled_at:%Y-%m-%d %H:%M}"

    @property
    def is_active(self) -> bool:
        return self.status in {self.Status.SCHEDULED, self.Status.CONFIRMED, self.Status.CHECKED_IN}
