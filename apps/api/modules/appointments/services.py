"""Appointment booking, rescheduling, completion and reminders."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from common.audit import log_audit
from common.exceptions import ConflictError, DomainError
from modules.blood_requests.models import BloodRequest, DonorResponse, RequestEvent
from modules.blood_requests.services import record_fulfillment
from modules.donors.models import DonationRecord, DonorProfile, ScreeningRecord
from modules.facilities.services import require_facility_staff
from modules.appointments.models import Appointment

logger = logging.getLogger(__name__)
SLOT_CAPACITY = 4


def parse_hours(facility) -> tuple[datetime.time, datetime.time]:
    raw = (facility.operating_hours or "09:00-17:00").split("-")
    try:
        start = datetime.strptime(raw[0].strip(), "%H:%M").time()
        end = datetime.strptime(raw[1].strip(), "%H:%M").time()
    except Exception:
        start = datetime.strptime("09:00", "%H:%M").time()
        end = datetime.strptime("17:00", "%H:%M").time()
    return start, end


def available_slots(facility, day) -> list[dict]:
    from django.utils import timezone as dj_tz

    start, end = parse_hours(facility)
    tz = dj_tz.get_current_timezone()
    naive_start = datetime.combine(day, start)
    naive_end = datetime.combine(day, end)
    cursor = timezone.make_aware(naive_start, tz)
    close = timezone.make_aware(naive_end, tz)
    now = timezone.now()
    slots = []
    while cursor < close:
        booked = Appointment.objects.filter(
            facility=facility,
            scheduled_at=cursor,
            status__in=[Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED, Appointment.Status.CHECKED_IN],
        ).count()
        slots.append(
            {
                "scheduled_at": cursor.isoformat(),
                "available": booked < SLOT_CAPACITY and cursor > now,
                "remaining": max(0, SLOT_CAPACITY - booked),
            }
        )
        cursor += timedelta(minutes=30)
    return slots


@transaction.atomic
def book_appointment(
    *,
    actor,
    donor: DonorProfile,
    facility,
    scheduled_at,
    request_obj: BloodRequest | None = None,
    notes: str = "",
    request=None,
) -> Appointment:
    if not facility.is_verified:
        raise DomainError("Select a verified facility.", code="facility_unverified")
    if scheduled_at <= timezone.now():
        raise DomainError("Select a future appointment time.", code="appointment_in_past")
    if scheduled_at > timezone.now() + timedelta(days=90):
        raise DomainError("Appointments can be booked up to 90 days ahead.", code="appointment_too_far")
    if donor.user_id != actor.id:
        require_facility_staff(actor, facility)

    # Lock the donor row so concurrent booking attempts serialise.
    DonorProfile.objects.select_for_update().get(pk=donor.pk)
    end = scheduled_at + timedelta(minutes=30)
    overlap = Appointment.objects.filter(
        donor=donor,
        status__in=[Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED, Appointment.Status.CHECKED_IN],
        scheduled_at__lt=end,
        scheduled_at__gt=scheduled_at - timedelta(minutes=30),
    ).exists()
    if overlap:
        raise ConflictError("You already have an appointment in this time slot.", code="appointment_conflict", status_code=409)
    same_slot_count = Appointment.objects.filter(
        facility=facility,
        scheduled_at=scheduled_at,
        status__in=[Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED, Appointment.Status.CHECKED_IN],
    ).count()
    if same_slot_count >= SLOT_CAPACITY:
        raise ConflictError("This facility slot is full. Choose another time.", code="slot_full", status_code=409)

    if request_obj:
        if request_obj.facility_id != facility.id:
            raise DomainError("Appointments for a request must be at the requesting facility.", code="facility_mismatch")
        response = DonorResponse.objects.filter(request=request_obj, donor=donor).first()
        if not response or response.status != DonorResponse.Status.ACCEPTED:
            raise DomainError("Accept the donation invitation before booking.", code="invitation_not_accepted", status_code=403)
        if not request_obj.is_open:
            raise DomainError("This request is closed.", code="request_closed")
    if donor.last_donation_date:
        earliest = donor.last_donation_date + timedelta(days=settings.DONOR_MIN_INTERVAL_DAYS)
        if scheduled_at.date() < earliest:
            raise DomainError(
                f"Your recorded donation interval is not met until {earliest.isoformat()}. A clinician can advise.",
                code="donation_interval_not_met",
            )

    appointment = Appointment.objects.create(
        donor=donor,
        facility=facility,
        request=request_obj,
        scheduled_at=scheduled_at,
        created_by=actor,
        notes_private=notes[:1000],
        timezone_name=settings.TIME_ZONE,
    )
    if request_obj:
        request_obj.events.create(
            event_type=RequestEvent.EventType.APPOINTMENT_BOOKED,
            actor=actor,
            message=f"Donation appointment booked for {scheduled_at:%d %b %Y %H:%M}.",
        )
    from modules.blood_requests.services import notify_safely

    notify_safely(
        user=donor.user,
        notification_type="appointment.confirmed",
        title="Donation appointment confirmed",
        body=f"{facility.name} · {scheduled_at:%d %b %Y, %H:%M}. Bring a photo ID.",
        data={"appointment_id": str(appointment.id)},
        priority="normal",
        dedupe_key=f"appointment-confirmed:{appointment.id}",
    )
    log_audit(
        actor=actor,
        action="appointment.booked",
        entity_type="appointment",
        entity_id=appointment.id,
        metadata={"facility": str(facility.id)},
        request=request,
    )
    return appointment


@transaction.atomic
def reschedule_appointment(appointment: Appointment, *, actor, scheduled_at, request=None) -> Appointment:
    appointment = Appointment.objects.select_for_update().select_related("donor", "facility").get(pk=appointment.pk)
    if appointment.donor.user_id != actor.id:
        require_facility_staff(actor, appointment.facility)
    if not appointment.is_active:
        raise DomainError("Only active appointments can be rescheduled.", code="appointment_closed", status_code=409)
    if scheduled_at <= timezone.now():
        raise DomainError("Select a future time.", code="appointment_in_past")
    new_appointment = book_appointment(
        actor=actor,
        donor=appointment.donor,
        facility=appointment.facility,
        scheduled_at=scheduled_at,
        request_obj=appointment.request,
        notes="Rescheduled",
        request=request,
    )
    appointment.status = Appointment.Status.RESCHEDULED
    appointment.save(update_fields=["status", "updated_at"])
    new_appointment.rescheduled_from = appointment
    new_appointment.save(update_fields=["rescheduled_from"])
    return new_appointment


@transaction.atomic
def cancel_appointment(appointment: Appointment, *, actor, reason: str = "", request=None) -> Appointment:
    appointment = Appointment.objects.select_for_update().select_related("donor", "facility").get(pk=appointment.pk)
    if appointment.donor.user_id != actor.id:
        require_facility_staff(actor, appointment.facility)
    if not appointment.is_active:
        raise DomainError("Appointment is already closed.", code="appointment_closed", status_code=409)
    appointment.status = Appointment.Status.CANCELLED
    appointment.cancellation_reason = reason[:300]
    appointment.save(update_fields=["status", "cancellation_reason", "updated_at"])
    from modules.blood_requests.services import notify_safely

    if appointment.donor.user_id != actor.id:
        notify_safely(
            user=appointment.donor.user,
            notification_type="appointment.cancelled",
            title="Donation appointment cancelled",
            body=f"{appointment.facility.name} cancelled your appointment. Please rebook if you wish to donate.",
            data={"appointment_id": str(appointment.id)},
            dedupe_key=f"appointment-cancelled:{appointment.id}",
        )
    log_audit(actor=actor, action="appointment.cancelled", entity_type="appointment", entity_id=appointment.id, request=request)
    return appointment


@transaction.atomic
def complete_appointment(
    appointment: Appointment,
    *,
    actor,
    outcome: str,
    component: str = "whole_blood",
    units: int = 1,
    notes: str = "",
    request=None,
) -> dict:
    appointment = Appointment.objects.select_for_update().select_related("donor__user", "facility", "request").get(pk=appointment.pk)
    require_facility_staff(actor, appointment.facility)
    if appointment.status not in {Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED, Appointment.Status.CHECKED_IN}:
        raise DomainError("Appointment is not open for completion.", code="appointment_closed", status_code=409)
    if outcome not in {"donated", "deferred", "not_eligible"}:
        raise DomainError("Invalid outcome.", code="invalid_outcome")
    if outcome == "donated" and component not in {"rbc", "plasma", "platelets", "whole_blood"}:
        raise DomainError("Invalid component.", code="invalid_component")

    ScreeningRecord.objects.create(
        profile=appointment.donor,
        answers={"staff_recorded_outcome": outcome},
        outcome=(
            ScreeningRecord.Outcome.NO_FLAGS_REPORTED if outcome == "donated" else ScreeningRecord.Outcome.FLAGS_REPORTED
        ),
        notes_private=notes[:2000],
        recorded_by=actor,
    )
    appointment.status = Appointment.Status.COMPLETED
    appointment.notes_private = (appointment.notes_private + "\n" + notes)[:4000]
    appointment.save(update_fields=["status", "notes_private", "updated_at"])

    donation = None
    if outcome == "donated":
        donation = DonationRecord.objects.create(
            profile=appointment.donor,
            facility=appointment.facility,
            appointment=appointment,
            request=appointment.request,
            component=component,
            units=1,
            donated_at=timezone.localdate(),
            status=DonationRecord.Status.RECORDED,
            notes_private=notes[:1000],
            created_by=actor,
        )
        profile = DonorProfile.objects.select_for_update().get(pk=appointment.donor_id)
        profile.last_donation_date = donation.donated_at
        profile.total_donations += 1
        profile.save(update_fields=["last_donation_date", "total_donations", "updated_at"])
        if appointment.request:
            DonorResponse.objects.filter(request=appointment.request, donor=profile).update(
                status=DonorResponse.Status.COMPLETED, updated_at=timezone.now()
            )
            try:
                record_fulfillment(
                    appointment.request,
                    actor=actor,
                    units=1,
                    note=f"Donation recorded via appointment {appointment.id}.",
                    request=request,
                )
            except DomainError:
                logger.warning("Fulfilment not recorded for request %s", appointment.request_id)

    from modules.blood_requests.services import notify_safely

    notify_safely(
        user=appointment.donor.user,
        notification_type="appointment.completed",
        title="Donation appointment completed",
        body=(
            f"Thank you for donating at {appointment.facility.name}. Your donation will be tested and processed by the facility."
            if outcome == "donated"
            else f"Your appointment at {appointment.facility.name} was recorded as {outcome}. A clinician can explain next steps."
        ),
        data={"appointment_id": str(appointment.id)},
        dedupe_key=f"appointment-completed:{appointment.id}",
    )
    log_audit(
        actor=actor,
        action="appointment.completed",
        entity_type="appointment",
        entity_id=appointment.id,
        metadata={"outcome": outcome, "donation_id": str(donation.id) if donation else None},
        request=request,
    )
    return {"appointment": appointment, "donation": donation}


def appointments_for(user):
    qs = Appointment.objects.select_related("donor__user", "facility", "request")
    if user.has_role("super_admin", "regional_admin"):
        return qs
    facility_ids = list(user.facility_roles.filter(is_active=True).values_list("facility_id", flat=True))
    profile = DonorProfile.objects.filter(user=user).first()
    from django.db.models import Q

    query = Q(facility_id__in=facility_ids)
    if profile:
        query |= Q(donor=profile)
    return qs.filter(query).distinct()


def send_due_reminders() -> int:
    window_start = timezone.now()
    window_end = window_start + timedelta(hours=24)
    due = Appointment.objects.filter(
        status__in=[Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED],
        scheduled_at__gte=window_start,
        scheduled_at__lte=window_end,
        reminder_sent_at__isnull=True,
    ).select_related("donor__user", "facility")
    count = 0
    from modules.blood_requests.services import notify_safely

    for appointment in due:
        notify_safely(
            user=appointment.donor.user,
            notification_type="appointment.reminder",
            title="Donation appointment tomorrow",
            body=f"Reminder: {appointment.facility.name} · {appointment.scheduled_at:%d %b %Y, %H:%M}.",
            data={"appointment_id": str(appointment.id)},
            dedupe_key=f"appointment-reminder:{appointment.id}",
        )
        appointment.reminder_sent_at = timezone.now()
        appointment.save(update_fields=["reminder_sent_at"])
        count += 1
    return count
