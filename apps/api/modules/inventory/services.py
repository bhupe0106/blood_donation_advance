"""Inventory services with row locking and an append-only ledger."""
from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from common.audit import log_audit
from common.exceptions import ConflictError, DomainError, NotFoundError
from modules.blood_requests.models import BloodRequest
from modules.facilities.models import Facility
from modules.facilities.services import require_facility_staff
from modules.inventory.models import (
    COMPONENT_SHELF_LIFE_DAYS,
    BloodUnit,
    InventoryMovement,
    StockReservation,
)


def _movement(unit, movement_type, *, actor, from_status="", to_status="", reason="", metadata=None) -> InventoryMovement:
    return InventoryMovement.objects.create(
        unit=unit,
        facility=unit.facility,
        movement_type=movement_type,
        from_status=from_status[:60],
        to_status=to_status[:60],
        actor=actor,
        reason=reason[:300],
        metadata=metadata or {},
    )


@transaction.atomic
def register_unit(*, actor, facility: Facility, data: dict, request=None) -> BloodUnit:
    require_facility_staff(actor, facility)
    if not facility.is_verified:
        raise DomainError("Inventory can only be managed for verified facilities.", code="facility_unverified")
    component = data["component"]
    collection_date = data["collection_date"]
    expiry_date = data.get("expiry_date") or collection_date + timedelta(days=COMPONENT_SHELF_LIFE_DAYS[component])
    if expiry_date <= collection_date:
        raise DomainError("Expiry date must be after collection date.", code="invalid_expiry")
    if expiry_date < timezone.localdate():
        raise DomainError("Cannot register an already expired unit.", code="unit_expired")
    unit = BloodUnit.objects.create(
        facility=facility,
        component=component,
        blood_group=data["blood_group"],
        collection_date=collection_date,
        expiry_date=expiry_date,
        processing_status=data.get("processing_status", BloodUnit.ProcessingStatus.COLLECTED),
        testing_status=data.get("testing_status", BloodUnit.TestingStatus.PENDING),
        current_location=data.get("current_location", "Main blood bank"),
        traceability_reference=data.get("traceability_reference", "")[:120],
        notes=data.get("notes", "")[:300],
    )
    _movement(unit, InventoryMovement.MovementType.REGISTERED, actor=actor, to_status="in_storage", reason="Unit registered")
    log_audit(
        actor=actor,
        action="inventory.unit_registered",
        entity_type="blood_unit",
        entity_id=unit.id,
        metadata={"facility": str(facility.id), "component": component, "group": unit.blood_group},
        request=request,
    )
    return unit


@transaction.atomic
def update_unit(unit_id, *, actor, data: dict, request=None) -> BloodUnit:
    unit = BloodUnit.objects.select_for_update().select_related("facility").filter(id=unit_id).first()
    if not unit:
        raise NotFoundError("Blood unit not found.")
    require_facility_staff(actor, unit.facility)
    if unit.storage_status in {BloodUnit.StorageStatus.ISSUED, BloodUnit.StorageStatus.DISCARDED}:
        raise DomainError("Issued or discarded units cannot be edited.", code="unit_locked")
    old = f"{unit.testing_status}/{unit.processing_status}/{unit.storage_status}"
    for field in ("testing_status", "processing_status", "current_location", "notes"):
        if field in data:
            setattr(unit, field, data[field])
    if data.get("testing_status") == BloodUnit.TestingStatus.FAILED:
        if unit.reservation_status == BloodUnit.ReservationStatus.RESERVED:
            raise DomainError("Release the active reservation before failing a unit.", code="unit_reserved")
        unit.storage_status = BloodUnit.StorageStatus.QUARANTINED
    unit.save()
    _movement(
        unit,
        InventoryMovement.MovementType.TESTING_UPDATED
        if "testing_status" in data
        else InventoryMovement.MovementType.PROCESSING_UPDATED,
        actor=actor,
        from_status=old,
        to_status=f"{unit.testing_status}/{unit.processing_status}/{unit.storage_status}",
        reason=data.get("reason", "Unit status updated"),
    )
    log_audit(
        actor=actor,
        action="inventory.unit_updated",
        entity_type="blood_unit",
        entity_id=unit.id,
        metadata={"testing": unit.testing_status, "storage": unit.storage_status},
        request=request,
    )
    return unit


@transaction.atomic
def reserve_units(
    *,
    actor,
    request_obj: BloodRequest,
    unit_ids: list[str] | None = None,
    units: int = 1,
    request=None,
) -> list[StockReservation]:
    """Reserve units atomically. Prevents double reservation and negative stock."""
    facility_id = request_obj.facility_id
    facility = Facility.objects.get(id=facility_id)
    require_facility_staff(actor, facility)
    if request_obj.verification_status != BloodRequest.VerificationStatus.VERIFIED:
        raise DomainError("Reserve stock only for verified requests.", code="request_unverified")

    today = timezone.localdate()
    base_qs = BloodUnit.objects.select_for_update().filter(
        facility=facility,
        component=request_obj.component,
        blood_group=request_obj.blood_group,
        storage_status=BloodUnit.StorageStatus.IN_STORAGE,
        reservation_status=BloodUnit.ReservationStatus.AVAILABLE,
        testing_status=BloodUnit.TestingStatus.PASSED,
        expiry_date__gte=today,
    )
    if unit_ids:
        qs = base_qs.filter(id__in=unit_ids)
        units = len(unit_ids)
    else:
        units = max(1, min(int(units), request_obj.units_remaining or 1))
        qs = base_qs.order_by("expiry_date")[:units]
    selected = list(qs)
    if len(selected) < units:
        raise ConflictError(
            f"Only {len(selected)} suitable unit(s) available; requested {units}. No units were reserved.",
            code="insufficient_stock",
        )

    reservations = []
    now = timezone.now()
    for unit in selected:
        if not unit.is_operationally_available:
            raise ConflictError(f"Unit {unit.unit_code} is no longer available.", code="unit_unavailable")
        old_status = unit.storage_status
        unit.storage_status = BloodUnit.StorageStatus.RESERVED
        unit.reservation_status = BloodUnit.ReservationStatus.RESERVED
        unit.save(update_fields=["storage_status", "reservation_status", "updated_at"])
        reservation = StockReservation.objects.create(
            unit=unit,
            request=request_obj,
            reserved_by=actor,
            expires_at=now + timedelta(hours=24),
            note=f"Reserved for {request_obj.request_code}",
        )
        _movement(
            unit,
            InventoryMovement.MovementType.RESERVED,
            actor=actor,
            from_status=old_status,
            to_status="reserved",
            reason=f"Reserved for {request_obj.request_code}",
            metadata={"request_id": str(request_obj.id), "reservation_id": str(reservation.id)},
        )
        reservations.append(reservation)
    log_audit(
        actor=actor,
        action="inventory.units_reserved",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"count": len(reservations), "facility": str(facility.id)},
        request=request,
    )
    return reservations


@transaction.atomic
def release_reservation(reservation_id, *, actor, request=None) -> StockReservation:
    reservation = (
        StockReservation.objects.select_for_update().select_related("unit__facility").filter(id=reservation_id).first()
    )
    if not reservation:
        raise NotFoundError("Reservation not found.")
    require_facility_staff(actor, reservation.unit.facility)
    if reservation.status != StockReservation.Status.ACTIVE:
        raise DomainError("Reservation is not active.", code="reservation_not_active", status_code=409)
    reservation.status = StockReservation.Status.RELEASED
    reservation.released_at = timezone.now()
    reservation.save(update_fields=["status", "released_at"])
    unit = BloodUnit.objects.select_for_update().get(id=reservation.unit_id)
    unit.storage_status = BloodUnit.StorageStatus.IN_STORAGE
    unit.reservation_status = BloodUnit.ReservationStatus.AVAILABLE
    unit.save(update_fields=["storage_status", "reservation_status", "updated_at"])
    _movement(
        unit,
        InventoryMovement.MovementType.RELEASED,
        actor=actor,
        from_status="reserved",
        to_status="in_storage",
        reason="Reservation released",
        metadata={"reservation_id": str(reservation.id)},
    )
    log_audit(
        actor=actor,
        action="inventory.reservation_released",
        entity_type="stock_reservation",
        entity_id=reservation.id,
        request=request,
    )
    return reservation


@transaction.atomic
def issue_reservation(reservation_id, *, actor, request=None) -> StockReservation:
    reservation = (
        StockReservation.objects.select_for_update().select_related("unit__facility").filter(id=reservation_id).first()
    )
    if not reservation:
        raise NotFoundError("Reservation not found.")
    require_facility_staff(actor, reservation.unit.facility)
    if reservation.status != StockReservation.Status.ACTIVE:
        raise DomainError("Reservation is not active.", code="reservation_not_active", status_code=409)
    if reservation.expires_at <= timezone.now():
        raise DomainError("Reservation has expired.", code="reservation_expired", status_code=409)
    unit = BloodUnit.objects.select_for_update().get(id=reservation.unit_id)
    unit.storage_status = BloodUnit.StorageStatus.ISSUED
    unit.reservation_status = BloodUnit.ReservationStatus.CONSUMED
    unit.save(update_fields=["storage_status", "reservation_status", "updated_at"])
    reservation.status = StockReservation.Status.FULFILLED
    reservation.released_at = timezone.now()
    reservation.save(update_fields=["status", "released_at"])
    _movement(
        unit,
        InventoryMovement.MovementType.ISSUED,
        actor=actor,
        from_status="reserved",
        to_status="issued",
        reason="Unit issued to facility",
        metadata={"reservation_id": str(reservation.id)},
    )
    log_audit(
        actor=actor,
        action="inventory.unit_issued",
        entity_type="stock_reservation",
        entity_id=reservation.id,
        request=request,
    )
    return reservation


@transaction.atomic
def discard_unit(unit_id, *, actor, reason: str, request=None) -> BloodUnit:
    unit = BloodUnit.objects.select_for_update().select_related("facility").filter(id=unit_id).first()
    if not unit:
        raise NotFoundError("Blood unit not found.")
    require_facility_staff(actor, unit.facility)
    if not reason or len(reason.strip()) < 3:
        raise DomainError("Provide a discard reason.", code="reason_required")
    if unit.reservation_status == BloodUnit.ReservationStatus.RESERVED:
        raise DomainError("Release or issue the active reservation first.", code="unit_reserved")
    unit.storage_status = BloodUnit.StorageStatus.DISCARDED
    unit.reservation_status = BloodUnit.ReservationStatus.CONSUMED
    unit.save(update_fields=["storage_status", "reservation_status", "updated_at"])
    _movement(unit, InventoryMovement.MovementType.DISCARDED, actor=actor, to_status="discarded", reason=reason)
    log_audit(actor=actor, action="inventory.unit_discarded", entity_type="blood_unit", entity_id=unit.id, request=request)
    return unit


def expire_reservations() -> int:
    now = timezone.now()
    count = 0
    for reservation in StockReservation.objects.filter(status=StockReservation.Status.ACTIVE, expires_at__lt=now).select_related("unit"):
        try:
            with transaction.atomic():
                reservation = StockReservation.objects.select_for_update().select_related("unit").get(pk=reservation.pk)
                if reservation.status != StockReservation.Status.ACTIVE:
                    continue
                reservation.status = StockReservation.Status.EXPIRED
                reservation.save(update_fields=["status"])
                unit = BloodUnit.objects.select_for_update().get(pk=reservation.unit_id)
                unit.storage_status = BloodUnit.StorageStatus.IN_STORAGE
                unit.reservation_status = BloodUnit.ReservationStatus.AVAILABLE
                unit.save(update_fields=["storage_status", "reservation_status", "updated_at"])
                _movement(
                    unit,
                    InventoryMovement.MovementType.RELEASED,
                    actor=None,
                    from_status="reserved",
                    to_status="in_storage",
                    reason="Reservation expired automatically",
                    metadata={"reservation_id": str(reservation.id)},
                )
                count += 1
        except Exception:  # pragma: no cover
            continue
    return count


def facility_summary(facility: Facility) -> dict:
    today = timezone.localdate()
    units = BloodUnit.objects.filter(facility=facility)
    available = units.filter(
        storage_status=BloodUnit.StorageStatus.IN_STORAGE,
        reservation_status=BloodUnit.ReservationStatus.AVAILABLE,
        testing_status=BloodUnit.TestingStatus.PASSED,
        expiry_date__gte=today,
    )
    by_component = list(available.values("component").annotate(count=Count("id")).order_by("component"))
    by_group = list(available.values("blood_group").annotate(count=Count("id")).order_by("blood_group"))
    expiring = units.filter(
        storage_status__in=[BloodUnit.StorageStatus.IN_STORAGE, BloodUnit.StorageStatus.RESERVED],
        expiry_date__gte=today,
        expiry_date__lte=today + timedelta(days=7),
    )
    low_threshold = 5
    low_stock = [row for row in by_component if row["count"] < low_threshold]
    return {
        "facility_id": str(facility.id),
        "facility_name": facility.name,
        "available_units": available.count(),
        "reserved_units": units.filter(storage_status=BloodUnit.StorageStatus.RESERVED).count(),
        "pending_testing": units.filter(testing_status=BloodUnit.TestingStatus.PENDING).count(),
        "expiring_in_7_days": expiring.count(),
        "expired_units": units.filter(
            expiry_date__lt=today,
            storage_status__in=[BloodUnit.StorageStatus.IN_STORAGE, BloodUnit.StorageStatus.RESERVED],
        ).count(),
        "by_component": by_component,
        "by_blood_group": by_group,
        "low_stock_components": low_stock,
        "low_stock_threshold": low_threshold,
        "data_source": "live_facility_inventory",
        "clinical_note": "Operational counts only. Clinical suitability and cross-matching are performed by facility staff.",
    }
