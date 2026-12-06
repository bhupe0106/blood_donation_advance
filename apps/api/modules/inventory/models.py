"""Blood units, immutable movements and transactional reservations.

``testing_status`` and ``storage_status`` reflect records entered by authorised
facility staff. The application never infers clinical suitability beyond these
recorded operational states; cross-matching and release remain facility duties.
"""
from __future__ import annotations

import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from common.geo import BLOOD_GROUPS
from common.models import TimeStampedModel, UUIDModel

COMPONENT_SHELF_LIFE_DAYS = {
    "whole_blood": 35,
    "rbc": 42,
    "platelets": 5,
    "plasma": 365,
}


def generate_unit_code() -> str:
    return f"PU-{secrets.token_hex(4).upper()}"


class BloodUnit(UUIDModel, TimeStampedModel):
    class Component(models.TextChoices):
        RBC = "rbc", "Red blood cells"
        PLASMA = "plasma", "Plasma"
        PLATELETS = "platelets", "Platelets"
        WHOLE_BLOOD = "whole_blood", "Whole blood"

    class ProcessingStatus(models.TextChoices):
        COLLECTED = "collected", "Collected"
        SEPARATED = "separated", "Separated / processed"
        QUARANTINED = "quarantined", "Quarantined"

    class TestingStatus(models.TextChoices):
        PENDING = "pending", "Testing pending"
        PASSED = "passed", "Testing passed (recorded by lab)"
        FAILED = "failed", "Testing failed"

    class StorageStatus(models.TextChoices):
        IN_STORAGE = "in_storage", "In storage"
        RESERVED = "reserved", "Reserved"
        ISSUED = "issued", "Issued"
        DISCARDED = "discarded", "Discarded"
        EXPIRED = "expired", "Expired"
        QUARANTINED = "quarantined", "Quarantined"

    class ReservationStatus(models.TextChoices):
        AVAILABLE = "available", "Available"
        RESERVED = "reserved", "Reserved"
        CONSUMED = "consumed", "Consumed"
        RELEASED = "released", "Released"

    unit_code = models.CharField(max_length=24, unique=True, default=generate_unit_code, editable=False)
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="blood_units")
    component = models.CharField(max_length=30, choices=Component.choices, db_index=True)
    blood_group = models.CharField(max_length=3, choices=[(g, g) for g in BLOOD_GROUPS], db_index=True)
    collection_date = models.DateField()
    expiry_date = models.DateField(db_index=True)
    processing_status = models.CharField(
        max_length=20, choices=ProcessingStatus.choices, default=ProcessingStatus.COLLECTED
    )
    testing_status = models.CharField(max_length=20, choices=TestingStatus.choices, default=TestingStatus.PENDING, db_index=True)
    storage_status = models.CharField(
        max_length=20, choices=StorageStatus.choices, default=StorageStatus.IN_STORAGE, db_index=True
    )
    reservation_status = models.CharField(
        max_length=20, choices=ReservationStatus.choices, default=ReservationStatus.AVAILABLE, db_index=True
    )
    current_location = models.CharField(max_length=120, default="Main blood bank")
    traceability_reference = models.CharField(max_length=120, blank=True)
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["expiry_date"]
        indexes = [
            models.Index(fields=["facility", "component", "blood_group", "storage_status"]),
            models.Index(fields=["facility", "expiry_date"]),
        ]
        constraints = [
            models.CheckConstraint(check=models.Q(expiry_date__gte=models.F("collection_date")), name="unit_expiry_after_collection"),
        ]

    def __str__(self) -> str:
        return f"{self.unit_code} {self.blood_group} {self.component}"

    @property
    def is_expired(self) -> bool:
        return self.expiry_date < timezone.localdate()

    @property
    def days_to_expiry(self) -> int:
        return (self.expiry_date - timezone.localdate()).days

    @property
    def is_operationally_available(self) -> bool:
        return (
            self.storage_status == self.StorageStatus.IN_STORAGE
            and self.reservation_status == self.ReservationStatus.AVAILABLE
            and self.testing_status == self.TestingStatus.PASSED
            and not self.is_expired
        )


class InventoryMovement(UUIDModel):
    """Append-only movement ledger. Updates and deletes are blocked."""

    class MovementType(models.TextChoices):
        REGISTERED = "registered", "Unit registered"
        TESTING_UPDATED = "testing_updated", "Testing status updated"
        PROCESSING_UPDATED = "processing_updated", "Processing status updated"
        RESERVED = "reserved", "Reserved"
        RELEASED = "released", "Reservation released"
        ISSUED = "issued", "Issued"
        DISCARDED = "discarded", "Discarded"
        EXPIRED = "expired", "Expired"
        ADJUSTED = "adjusted", "Adjusted"
        TRANSFERRED = "transferred", "Transferred"

    unit = models.ForeignKey(BloodUnit, on_delete=models.PROTECT, related_name="movements")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="inventory_movements")
    movement_type = models.CharField(max_length=30, choices=MovementType.choices, db_index=True)
    from_status = models.CharField(max_length=60, blank=True)
    to_status = models.CharField(max_length=60, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="inventory_movements"
    )
    reason = models.CharField(max_length=300, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["facility", "created_at"])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Inventory movements are immutable")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Inventory movements cannot be deleted")


class StockReservation(UUIDModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        FULFILLED = "fulfilled", "Fulfilled"
        RELEASED = "released", "Released"
        EXPIRED = "expired", "Expired"

    unit = models.ForeignKey(BloodUnit, on_delete=models.PROTECT, related_name="reservations")
    request = models.ForeignKey(
        "blood_requests.BloodRequest", on_delete=models.SET_NULL, null=True, blank=True, related_name="stock_reservations"
    )
    reserved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reservations_made"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    released_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["unit"],
                condition=models.Q(status="active"),
                name="uniq_active_reservation_per_unit",
            )
        ]
        indexes = [models.Index(fields=["status", "expires_at"])]
