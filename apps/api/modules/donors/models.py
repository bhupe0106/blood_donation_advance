"""Donor profiles, consent, informational screening and donation history."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.geo import BLOOD_GROUPS
from common.models import TimeStampedModel, UUIDModel


class DonorProfile(UUIDModel, TimeStampedModel):
    class VerificationStatus(models.TextChoices):
        UNVERIFIED = "unverified", "Unverified"
        PENDING = "pending", "Pending review"
        VERIFIED = "verified", "Verified"

    BLOOD_GROUP_CHOICES = [(g, g) for g in BLOOD_GROUPS]
    GENDER_CHOICES = [("female", "Female"), ("male", "Male"), ("other", "Other"), ("prefer_not_to_say", "Prefer not to say")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="donor_profile")
    display_name = models.CharField(max_length=120, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES, blank=True, db_index=True)
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES, blank=True)
    address_line = models.CharField(max_length=240, blank=True)
    city = models.CharField(max_length=100, blank=True, db_index=True)
    state = models.CharField(max_length=100, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    donation_radius_km = models.PositiveSmallIntegerField(default=25)
    is_available = models.BooleanField(default=True, db_index=True)
    last_donation_date = models.DateField(null=True, blank=True)
    total_donations = models.PositiveIntegerField(default=0)
    matching_consent = models.BooleanField(default=False, db_index=True)
    contact_sharing_consent = models.BooleanField(default=False)
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.UNVERIFIED
    )
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["blood_group", "is_available", "matching_consent"]),
            models.Index(fields=["city", "is_available"]),
            models.Index(fields=["latitude", "longitude"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.full_name} ({self.blood_group or 'group pending'})"

    @property
    def age(self) -> int | None:
        if not self.date_of_birth:
            return None
        from django.utils import timezone

        today = timezone.localdate()
        return today.year - self.date_of_birth.year - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))

    @property
    def is_profile_complete(self) -> bool:
        return bool(self.date_of_birth and self.blood_group and self.city and self.latitude is not None and self.longitude is not None)

    @property
    def has_location(self) -> bool:
        return self.latitude is not None and self.longitude is not None

    def completion_score(self) -> int:
        checks = [
            bool(self.date_of_birth),
            bool(self.blood_group),
            bool(self.user.phone),
            self.user.is_phone_verified,
            bool(self.city and self.state),
            self.has_location,
            self.matching_consent,
            bool(self.emergency_contact_name),
        ]
        return int(round(100 * sum(1 for c in checks if c) / len(checks)))


class DonorConsent(UUIDModel):
    class ConsentType(models.TextChoices):
        DATA_PROCESSING = "data_processing", "Data processing"
        MATCHING = "matching", "Donor matching"
        CONTACT_SHARING = "contact_sharing", "Share verified contact with facility"
        EMAIL_UPDATES = "email_updates", "Donation updates by email"
        RESEARCH = "research", "De-identified research"

    profile = models.ForeignKey(DonorProfile, on_delete=models.CASCADE, related_name="consents")
    consent_type = models.CharField(max_length=30, choices=ConsentType.choices)
    version = models.CharField(max_length=20, default="1.0")
    granted = models.BooleanField(default=True)
    granted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["profile", "consent_type"])]


class ScreeningRecord(UUIDModel):
    """Self-reported pre-screening. Informational only — never eligibility."""

    class Outcome(models.TextChoices):
        NO_FLAGS_REPORTED = "no_flags_reported", "No flags reported (informational)"
        FLAGS_REPORTED = "flags_reported", "Flags reported — defer to clinician"
        NOT_COMPLETED = "not_completed", "Not completed"

    profile = models.ForeignKey(DonorProfile, on_delete=models.CASCADE, related_name="screenings")
    answers = models.JSONField(default=dict)
    outcome = models.CharField(max_length=30, choices=Outcome.choices)
    notes_private = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="screenings_recorded"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class DonationRecord(UUIDModel):
    class Status(models.TextChoices):
        RECORDED = "recorded", "Recorded"
        VERIFIED = "verified", "Verified by facility"
        VOID = "void", "Voided"

    profile = models.ForeignKey(DonorProfile, on_delete=models.PROTECT, related_name="donations")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="donations")
    appointment = models.ForeignKey(
        "appointments.Appointment", on_delete=models.SET_NULL, null=True, blank=True, related_name="donations"
    )
    request = models.ForeignKey(
        "blood_requests.BloodRequest", on_delete=models.SET_NULL, null=True, blank=True, related_name="donations"
    )
    component = models.CharField(max_length=30, choices=[("rbc", "Red blood cells"), ("plasma", "Plasma"), ("platelets", "Platelets"), ("whole_blood", "Whole blood")])
    units = models.PositiveSmallIntegerField(default=1)
    donated_at = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECORDED)
    unit_reference = models.CharField(max_length=80, blank=True)
    notes_private = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="donations_recorded"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-donated_at"]
        indexes = [models.Index(fields=["profile", "donated_at"])]


class DataSubjectRequest(UUIDModel):
    class Type(models.TextChoices):
        EXPORT = "export", "Data export"
        DELETION = "deletion", "Account & data deletion"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        REJECTED = "rejected", "Rejected"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="data_requests")
    request_type = models.CharField(max_length=20, choices=Type.choices)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    resolution_notes = models.TextField(blank=True)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="data_requests_processed"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
