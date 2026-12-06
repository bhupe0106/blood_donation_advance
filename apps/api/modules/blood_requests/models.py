"""Blood request lifecycle, donor responses and immutable timeline events."""
from __future__ import annotations

import secrets

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from common.geo import BLOOD_GROUPS
from common.models import TimeStampedModel, UUIDModel


def generate_request_code() -> str:
    return f"BR-{secrets.token_hex(3).upper()}"


class BloodRequest(UUIDModel, TimeStampedModel):
    class Component(models.TextChoices):
        RBC = "rbc", "Red blood cells"
        PLASMA = "plasma", "Plasma"
        PLATELETS = "platelets", "Platelets"
        WHOLE_BLOOD = "whole_blood", "Whole blood"

    class Urgency(models.TextChoices):
        ROUTINE = "routine", "Routine (within 5 days)"
        URGENT = "urgent", "Urgent (within 24–72 hours)"
        CRITICAL = "critical", "Critical (within 24 hours)"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        PENDING_VERIFICATION = "pending_verification", "Pending verification"
        VERIFIED = "verified", "Verified"
        MATCHING = "matching_in_progress", "Matching in progress"
        DONORS_CONTACTED = "donors_contacted", "Donors contacted"
        PARTIAL = "partially_fulfilled", "Partially fulfilled"
        FULFILLED = "fulfilled", "Fulfilled"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"
        REJECTED = "rejected", "Rejected"

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    request_code = models.CharField(max_length=20, unique=True, default=generate_request_code, editable=False)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="blood_requests")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="blood_requests")
    patient_reference = models.CharField(max_length=80, help_text="Opaque hospital reference only. Never store patient name or ID.")
    component = models.CharField(max_length=30, choices=Component.choices)
    blood_group = models.CharField(max_length=3, choices=[(g, g) for g in BLOOD_GROUPS])
    units_required = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    units_fulfilled = models.PositiveSmallIntegerField(default=0)
    required_by = models.DateTimeField(db_index=True)
    urgency = models.CharField(max_length=20, choices=Urgency.choices, default=Urgency.ROUTINE, db_index=True)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.DRAFT, db_index=True)
    description = models.TextField(blank=True)
    is_emergency = models.BooleanField(default=False, db_index=True)
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="requests_verified"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=300, blank=True)
    assigned_coordinator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="coordinated_requests"
    )
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_broadcast_at = models.DateTimeField(null=True, blank=True)
    broadcast_count = models.PositiveSmallIntegerField(default=0)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["facility", "status"]),
            models.Index(fields=["status", "urgency", "required_by"]),
            models.Index(fields=["requester", "status"]),
            models.Index(fields=["blood_group", "component", "status"]),
        ]
        constraints = [
            models.CheckConstraint(check=models.Q(units_required__gte=1), name="request_units_min"),
            models.CheckConstraint(check=models.Q(units_fulfilled__gte=0), name="request_fulfilled_min"),
            models.CheckConstraint(check=models.Q(units_fulfilled__lte=models.F("units_required")), name="request_fulfilled_max"),
        ]

    def __str__(self) -> str:
        return f"{self.request_code} {self.blood_group} {self.component}"

    @property
    def units_remaining(self) -> int:
        return max(0, self.units_required - self.units_fulfilled)

    @property
    def is_open(self) -> bool:
        return self.status not in {
            self.Status.FULFILLED,
            self.Status.CANCELLED,
            self.Status.EXPIRED,
            self.Status.REJECTED,
        }


class RequestEvent(UUIDModel):
    class EventType(models.TextChoices):
        CREATED = "created", "Created"
        SUBMITTED = "submitted", "Submitted for verification"
        VERIFIED = "verified", "Verified by facility"
        REJECTED = "rejected", "Rejected"
        MATCHING_STARTED = "matching_started", "Matching started"
        DONORS_INVITED = "donors_invited", "Donors invited"
        DONOR_ACCEPTED = "donor_accepted", "Donor accepted"
        DONOR_DECLINED = "donor_declined", "Donor declined"
        APPOINTMENT_BOOKED = "appointment_booked", "Appointment booked"
        PARTIALLY_FULFILLED = "partially_fulfilled", "Partially fulfilled"
        FULFILLED = "fulfilled", "Fulfilled"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"
        NOTE = "note", "Note"
        ESCALATED = "escalated", "Escalated"

    request = models.ForeignKey(BloodRequest, on_delete=models.CASCADE, related_name="events")
    event_type = models.CharField(max_length=40, choices=EventType.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="request_events")
    message = models.CharField(max_length=300, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["request", "created_at"])]


class DonorResponse(UUIDModel):
    class Status(models.TextChoices):
        INVITED = "invited", "Invited"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        WITHDRAWN = "withdrawn", "Withdrawn"
        EXPIRED = "expired", "Expired"
        COMPLETED = "completed", "Donation completed"

    request = models.ForeignKey(BloodRequest, on_delete=models.CASCADE, related_name="donor_responses")
    donor = models.ForeignKey("donors.DonorProfile", on_delete=models.CASCADE, related_name="request_responses")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INVITED, db_index=True)
    match = models.ForeignKey(
        "matching.MatchingCandidate", on_delete=models.SET_NULL, null=True, blank=True, related_name="responses"
    )
    note = models.CharField(max_length=300, blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["request", "donor"], name="uniq_request_donor_response")]
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["request", "status"])]


# Valid transitions are enforced in services.transition_request.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    BloodRequest.Status.DRAFT: {BloodRequest.Status.SUBMITTED, BloodRequest.Status.CANCELLED},
    BloodRequest.Status.SUBMITTED: {
        BloodRequest.Status.PENDING_VERIFICATION,
        BloodRequest.Status.CANCELLED,
        BloodRequest.Status.EXPIRED,
    },
    BloodRequest.Status.PENDING_VERIFICATION: {
        BloodRequest.Status.VERIFIED,
        BloodRequest.Status.REJECTED,
        BloodRequest.Status.CANCELLED,
        BloodRequest.Status.EXPIRED,
    },
    BloodRequest.Status.VERIFIED: {
        BloodRequest.Status.MATCHING,
        BloodRequest.Status.PARTIAL,
        BloodRequest.Status.FULFILLED,
        BloodRequest.Status.CANCELLED,
        BloodRequest.Status.EXPIRED,
    },
    BloodRequest.Status.MATCHING: {
        BloodRequest.Status.DONORS_CONTACTED,
        BloodRequest.Status.PARTIAL,
        BloodRequest.Status.FULFILLED,
        BloodRequest.Status.CANCELLED,
        BloodRequest.Status.EXPIRED,
    },
    BloodRequest.Status.DONORS_CONTACTED: {
        BloodRequest.Status.PARTIAL,
        BloodRequest.Status.FULFILLED,
        BloodRequest.Status.CANCELLED,
        BloodRequest.Status.EXPIRED,
    },
    BloodRequest.Status.PARTIAL: {
        BloodRequest.Status.FULFILLED,
        BloodRequest.Status.CANCELLED,
        BloodRequest.Status.EXPIRED,
    },
    BloodRequest.Status.FULFILLED: set(),
    BloodRequest.Status.CANCELLED: set(),
    BloodRequest.Status.EXPIRED: set(),
    BloodRequest.Status.REJECTED: set(),
}
