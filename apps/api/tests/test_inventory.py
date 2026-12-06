"""Inventory reservations, ledger immutability and facility summaries."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from common.exceptions import ConflictError, DomainError
from modules.blood_requests.models import BloodRequest
from modules.blood_requests.services import create_request, verify_request
from modules.inventory.models import BloodUnit, InventoryMovement, StockReservation
from modules.inventory.services import (
    discard_unit,
    expire_reservations,
    facility_summary,
    issue_reservation,
    register_unit,
    release_reservation,
    reserve_units,
    update_unit,
)

pytestmark = pytest.mark.django_db


def verified_request(facility, patient, staff_user, *, units=2, component="rbc", blood_group="O+", ref="REF-INV"):
    request_obj = create_request(
        actor=patient,
        data={
            "facility": facility,
            "patient_reference": ref,
            "component": component,
            "blood_group": blood_group,
            "units_required": units,
            "required_by": timezone.now() + timedelta(days=1),
            "urgency": "urgent",
            "save_as_draft": False,
        },
    )
    verify_request(request_obj, actor=staff_user)
    return BloodRequest.objects.get(pk=request_obj.pk)


def make_unit(facility, staff_user, *, group="O+", component="rbc", passed=True, days_old=5):
    return register_unit(
        actor=staff_user,
        facility=facility,
        data={
            "component": component,
            "blood_group": group,
            "collection_date": timezone.localdate() - timedelta(days=days_old),
            "testing_status": "passed" if passed else "pending",
            "processing_status": "separated",
            "traceability_reference": f"TRACE-{timezone.now().timestamp()}",
        },
    )


def test_register_unit_sets_shelf_life_and_movement(facility, staff):
    staff_user = staff(facility)
    unit = make_unit(facility, staff_user)
    assert unit.expiry_date == unit.collection_date + timedelta(days=42)
    movement = unit.movements.get()
    assert movement.movement_type == InventoryMovement.MovementType.REGISTERED
    assert movement.facility_id == facility.id


def test_register_already_expired_unit_is_rejected(facility, staff):
    staff_user = staff(facility)
    with pytest.raises(DomainError) as excinfo:
        register_unit(
            actor=staff_user,
            facility=facility,
            data={
                "component": "rbc",
                "blood_group": "O+",
                "collection_date": timezone.localdate() - timedelta(days=60),
                "expiry_date": timezone.localdate() - timedelta(days=1),
                "testing_status": "passed",
            },
        )
    assert excinfo.value.default_code == "unit_expired"


def test_reservation_is_atomic_and_prevents_double_allocation(
    facility, staff, user_factory
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    other_patient = user_factory("patient")
    first_request = verified_request(facility, patient, hospital_user, ref="REF-INV-1")
    second_request = verified_request(
        facility, other_patient, hospital_user, units=1, ref="REF-INV-2"
    )
    unit = make_unit(facility, hospital_user)

    reservations = reserve_units(actor=hospital_user, request_obj=first_request, units=1)
    assert len(reservations) == 1
    unit.refresh_from_db()
    assert unit.storage_status == BloodUnit.StorageStatus.RESERVED
    assert unit.reservation_status == BloodUnit.ReservationStatus.RESERVED

    with pytest.raises(ConflictError) as excinfo:
        reserve_units(actor=hospital_user, request_obj=second_request, units=1)
    assert excinfo.value.default_code == "insufficient_stock"
    assert StockReservation.objects.filter(unit=unit, status="active").count() == 1


def test_release_returns_unit_to_available_stock(facility, staff, user_factory):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = verified_request(facility, patient, hospital_user)
    unit = make_unit(facility, hospital_user)
    reservation = reserve_units(actor=hospital_user, request_obj=request_obj, units=1)[0]

    released = release_reservation(reservation.id, actor=hospital_user)
    assert released.status == StockReservation.Status.RELEASED
    unit.refresh_from_db()
    assert unit.storage_status == BloodUnit.StorageStatus.IN_STORAGE
    assert unit.reservation_status == BloodUnit.ReservationStatus.AVAILABLE
    assert unit.movements.filter(movement_type="released").exists()


def test_issue_marks_unit_issued_and_closes_reservation(facility, staff, user_factory):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = verified_request(facility, patient, hospital_user)
    unit = make_unit(facility, hospital_user)
    reservation = reserve_units(actor=hospital_user, request_obj=request_obj, units=1)[0]

    issued = issue_reservation(reservation.id, actor=hospital_user)
    assert issued.status == StockReservation.Status.FULFILLED
    unit.refresh_from_db()
    assert unit.storage_status == BloodUnit.StorageStatus.ISSUED
    assert unit.reservation_status == BloodUnit.ReservationStatus.CONSUMED
    with pytest.raises(DomainError):
        issue_reservation(reservation.id, actor=hospital_user)


def test_insufficient_stock_rolls_back_everything(facility, staff, user_factory):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = verified_request(facility, patient, hospital_user, units=3)
    make_unit(facility, hospital_user)
    with pytest.raises(ConflictError):
        reserve_units(actor=hospital_user, request_obj=request_obj, units=3)
    assert StockReservation.objects.count() == 0
    assert BloodUnit.objects.filter(storage_status="reserved").count() == 0


def test_pending_testing_unit_is_not_reservable(facility, staff, user_factory):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = verified_request(facility, patient, hospital_user)
    make_unit(facility, hospital_user, passed=False)
    with pytest.raises(ConflictError):
        reserve_units(actor=hospital_user, request_obj=request_obj, units=1)


def test_failed_testing_quarantines_unit_and_blocks_discard_while_reserved(
    facility, staff, user_factory
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = verified_request(facility, patient, hospital_user)
    unit = make_unit(facility, hospital_user)
    reserve_units(actor=hospital_user, request_obj=request_obj, units=1)
    with pytest.raises(DomainError) as excinfo:
        update_unit(unit.id, actor=hospital_user, data={"testing_status": "failed"})
    assert excinfo.value.default_code == "unit_reserved"

    release_reservation(
        StockReservation.objects.get(unit=unit, status="active").id, actor=hospital_user
    )
    updated = update_unit(unit.id, actor=hospital_user, data={"testing_status": "failed"})
    assert updated.storage_status == BloodUnit.StorageStatus.QUARANTINED


def test_discard_requires_reason_and_is_audited(facility, staff):
    hospital_user = staff(facility)
    unit = make_unit(facility, hospital_user)
    with pytest.raises(DomainError):
        discard_unit(unit.id, actor=hospital_user, reason="")
    discarded = discard_unit(unit.id, actor=hospital_user, reason="Broken seal")
    assert discarded.storage_status == BloodUnit.StorageStatus.DISCARDED
    assert discarded.movements.filter(movement_type="discarded").exists()


def test_movements_are_immutable(facility, staff):
    hospital_user = staff(facility)
    unit = make_unit(facility, hospital_user)
    movement = unit.movements.get()
    with pytest.raises(PermissionError):
        movement.reason = "changed"
        movement.save()
    with pytest.raises(PermissionError):
        movement.delete()


def test_expired_reservation_returns_stock(facility, staff, user_factory):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = verified_request(facility, patient, hospital_user)
    unit = make_unit(facility, hospital_user)
    reservation = reserve_units(actor=hospital_user, request_obj=request_obj, units=1)[0]
    StockReservation.objects.filter(pk=reservation.pk).update(
        expires_at=timezone.now() - timedelta(minutes=5)
    )
    assert expire_reservations() == 1
    reservation.refresh_from_db()
    unit.refresh_from_db()
    assert reservation.status == StockReservation.Status.EXPIRED
    assert unit.storage_status == BloodUnit.StorageStatus.IN_STORAGE


def test_facility_summary_counts_live_stock(facility, staff, user_factory):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = verified_request(facility, patient, hospital_user)
    make_unit(facility, hospital_user, group="O+")
    make_unit(facility, hospital_user, group="A+")
    make_unit(facility, hospital_user, group="O+", passed=False)
    reserve_units(actor=hospital_user, request_obj=request_obj, units=1)

    summary = facility_summary(facility)
    assert summary["available_units"] == 1
    assert summary["reserved_units"] == 1
    assert summary["pending_testing"] == 1
    assert summary["data_source"] == "live_facility_inventory"
    assert summary["low_stock_threshold"] == 5
