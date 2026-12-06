"""Verified donation camps, registrations and participation certificates."""
from __future__ import annotations

import secrets

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel, UUIDModel


class DonationCamp(UUIDModel, TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending_verification", "Pending verification"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    organizer = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="camps")
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    address_line = models.CharField(max_length=240)
    city = models.CharField(max_length=100, db_index=True)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(default=50)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.DRAFT, db_index=True)
    rejection_reason = models.CharField(max_length=300, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="camps_verified"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="camps_created"
    )

    class Meta:
        ordering = ["starts_at"]
        indexes = [models.Index(fields=["status", "starts_at"]), models.Index(fields=["city", "status"])]
        constraints = [models.CheckConstraint(check=models.Q(ends_at__gt=models.F("starts_at")), name="camp_ends_after_start")]

    def __str__(self) -> str:
        return f"{self.name} ({self.city})"

    @property
    def registered_count(self) -> int:
        return self.registrations.filter(status=CampRegistration.Status.REGISTERED).count()


class CampRegistration(UUIDModel):
    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        CANCELLED = "cancelled", "Cancelled"
        ATTENDED = "attended", "Attended"
        NO_SHOW = "no_show", "No show"

    camp = models.ForeignKey(DonationCamp, on_delete=models.CASCADE, related_name="registrations")
    donor = models.ForeignKey("donors.DonorProfile", on_delete=models.CASCADE, related_name="camp_registrations")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REGISTERED)
    certificate_code = models.CharField(max_length=32, blank=True, unique=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [models.UniqueConstraint(fields=["camp", "donor"], name="uniq_camp_donor")]

    def issue_certificate(self) -> str:
        if not self.certificate_code:
            self.certificate_code = f"LLC-{secrets.token_hex(5).upper()}"
            self.save(update_fields=["certificate_code"])
        return self.certificate_code
