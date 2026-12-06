"""Appointment conflict, capacity, rescheduling and completion tests."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from common.exceptions import ConflictError, DomainError
from modules.appointments.models import Appointment
from modules.appointments.services import (
    book_appointment,
    cancel_appointment,
    complete_appointment,
    reschedule_appointment,
)
from modules.blood_requests.services import create_request, verify_request
from modules.donors.models import DonationRecord

pytestmark = pytest.mark.django_db


def future_slot(days=2, hour=10):
    day = timezone.localdate() + timedelta(days=days)
    naive = datetime.combine(day, datetime.min.time()).replace(hour=hour)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def test_booking_rejects_past_and_overlapping_slots(facility, donor_factory):
    donor = donor_factory()
    with pytest.raises(DomainError) as past:
        book_appointment(
            actor=donor.user, donor=donor, facility=facility, scheduled_at=timezone.now() - timedelta(hours=1)
        )
    assert past.value.default_code == "appointment_in_past"

    slot = future_slot()
    appointment = book_appointment(actor=donor.user, donor=donor, facility=facility, scheduled_at=slot)
    assert appointment.status == Appointment.Status.SCHEDULED
    with pytest.raises(ConflictError) as conflict:
        book_appointment(
            actor=donor.user, donor=donor, facility=facility, scheduled_at=slot + timedelta(minutes=15)
        )
    assert conflict.value.default_code == "appointment_conflict"


def test_slot_capacity_is_enforced(facility, donor_factory):
    slot = future_slot(hour=11)
    for _ in range(4):
        donor = donor_factory()
        book_appointment(actor=donor.user, donor=donor, facility=facility, scheduled_at=slot)
    fifth = donor_factory()
    with pytest.raises(ConflictError) as excinfo:
        book_appointment(actor=fifth.user, donor=fifth, facility=facility, scheduled_at=slot)
    assert excinfo.value.default_code == "slot_full"


def test_donation_interval_is_respected(facility, donor_factory):
    donor = donor_factory(last_donation_date=timezone.localdate() - timedelta(days=10))
    with pytest.raises(DomainError) as excinfo:
        book_appointment(
            actor=donor.user, donor=donor, facility=facility, scheduled_at=future_slot()
        )
    assert excinfo.value.default_code == "donation_interval_not_met"


def test_booking_for_request_requires_accepted_invitation(
    facility, staff, donor_factory, user_factory
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    donor = donor_factory()
    request_obj = create_request(
        actor=patient,
        data={
            "facility": facility,
            "patient_reference": "REF-APPT",
            "component": "rbc",
            "blood_group": "O+",
            "units_required": 1,
            "required_by": timezone.now() + timedelta(days=2),
            "urgency": "urgent",
            "save_as_draft": False,
        },
    )
    verify_request(request_obj, actor=hospital_user)
    with pytest.raises(DomainError) as excinfo:
        book_appointment(
            actor=donor.user,
            donor=donor,
            facility=facility,
            scheduled_at=future_slot(),
            request_obj=request_obj,
        )
    assert excinfo.value.default_code == "invitation_not_accepted"


def test_reschedule_creates_linked_new_appointment(facility, donor_factory):
    donor = donor_factory()
    first = book_appointment(
        actor=donor.user, donor=donor, facility=facility, scheduled_at=future_slot(days=2)
    )
    moved = reschedule_appointment(
        first, actor=donor.user, scheduled_at=future_slot(days=3)
    )
    first.refresh_from_db()
    assert first.status == Appointment.Status.RESCHEDULED
    assert moved.rescheduled_from_id == first.id
    assert moved.status == Appointment.Status.SCHEDULED


def test_cancel_closes_appointment(facility, donor_factory):
    donor = donor_factory()
    appointment = book_appointment(
        actor=donor.user, donor=donor, facility=facility, scheduled_at=future_slot()
    )
    cancelled = cancel_appointment(appointment, actor=donor.user, reason="Unwell")
    assert cancelled.status == Appointment.Status.CANCELLED
    with pytest.raises(DomainError):
        cancel_appointment(cancelled, actor=donor.user)


def test_completion_records_donation_and_updates_donor(facility, staff, donor_factory):
    hospital_user = staff(facility)
    donor = donor_factory()
    appointment = book_appointment(
        actor=donor.user, donor=donor, facility=facility, scheduled_at=future_slot()
    )
    result = complete_appointment(
        appointment,
        actor=hospital_user,
        outcome="donated",
        component="whole_blood",
        notes="Synthetic test donation record.",
    )
    appointment.refresh_from_db()
    donor.refresh_from_db()
    assert appointment.status == Appointment.Status.COMPLETED
    assert result["donation"] is not None
    assert DonationRecord.objects.filter(profile=donor).count() == 1
    assert donor.last_donation_date == timezone.localdate()
    assert donor.total_donations == 1
    with pytest.raises(DomainError):
        complete_appointment(appointment, actor=hospital_user, outcome="donated")


def test_deferred_completion_does_not_record_donation(facility, staff, donor_factory):
    hospital_user = staff(facility)
    donor = donor_factory()
    appointment = book_appointment(
        actor=donor.user, donor=donor, facility=facility, scheduled_at=future_slot()
    )
    result = complete_appointment(
        appointment, actor=hospital_user, outcome="deferred", notes="Low haemoglobin screening flag."
    )
    assert result["donation"] is None
    assert DonationRecord.objects.filter(profile=donor).count() == 0
