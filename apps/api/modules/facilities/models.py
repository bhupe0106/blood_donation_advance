"""Hospitals, blood banks and camp organisers with verification workflow."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel, UUIDModel


class Facility(UUIDModel, TimeStampedModel):
    class Type(models.TextChoices):
        HOSPITAL = "hospital", "Hospital"
        BLOOD_BANK = "blood_bank", "Blood bank"
        CAMP_ORGANIZER = "camp_organizer", "Camp organiser"

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending verification"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"
        SUSPENDED = "suspended", "Suspended"

    name = models.CharField(max_length=200)
    registration_number = models.CharField(max_length=80, unique=True)
    facility_type = models.CharField(max_length=30, choices=Type.choices)
    description = models.TextField(blank=True)
    address_line = models.CharField(max_length=240)
    city = models.CharField(max_length=100, db_index=True)
    state = models.CharField(max_length=100, db_index=True)
    pincode = models.CharField(max_length=10)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField()
    website = models.URLField(blank=True)
    operating_hours = models.CharField(max_length=120, default="09:00-17:00")
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING, db_index=True
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="facilities_verified"
    )
    rejection_reason = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="facilities_created"
    )

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["city", "facility_type"]),
            models.Index(fields=["verification_status", "is_active"]),
        ]
        verbose_name_plural = "facilities"

    def __str__(self) -> str:
        return f"{self.name} ({self.city})"

    @property
    def is_verified(self) -> bool:
        return self.verification_status == self.VerificationStatus.VERIFIED and self.is_active


class FacilityStaff(UUIDModel, TimeStampedModel):
    class StaffRole(models.TextChoices):
        MANAGER = "manager", "Facility manager"
        COORDINATOR = "coordinator", "Donation coordinator"
        VERIFIER = "verifier", "Request verifier"
        TECHNICIAN = "technician", "Blood bank technician"
        VOLUNTEER_LEAD = "volunteer_lead", "Volunteer lead"

    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="staff_members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="facility_roles")
    staff_role = models.CharField(max_length=30, choices=StaffRole.choices, default=StaffRole.COORDINATOR)
    is_active = models.BooleanField(default=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="facility_staff_added"
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "user"], name="uniq_facility_staff")]
        indexes = [models.Index(fields=["user", "is_active"])]

    def __str__(self) -> str:
        return f"{self.user.email} @ {self.facility.name}"


class FacilityVerification(UUIDModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"
        SUSPENDED = "suspended", "Suspended"

    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="verification_history")
    status = models.CharField(max_length=20, choices=Status.choices)
    notes = models.TextField(blank=True)
    documents_reference = models.CharField(max_length=300, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="facility_reviews"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
