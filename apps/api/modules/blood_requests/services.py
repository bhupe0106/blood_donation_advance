"""Blood request services: creation, verification, transitions, responses."""
from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from common.audit import log_audit
from common.exceptions import DomainError, NotFoundError, StateTransitionError
from common.realtime import broadcast_request_event
from modules.blood_requests.models import (
    ALLOWED_TRANSITIONS,
    BloodRequest,
    DonorResponse,
    RequestEvent,
)
from modules.facilities.models import Facility
from modules.facilities.services import staff_membership

logger = logging.getLogger(__name__)

OPEN_STATUSES = [
    BloodRequest.Status.DRAFT,
    BloodRequest.Status.SUBMITTED,
    BloodRequest.Status.PENDING_VERIFICATION,
    BloodRequest.Status.VERIFIED,
    BloodRequest.Status.MATCHING,
    BloodRequest.Status.DONORS_CONTACTED,
    BloodRequest.Status.PARTIAL,
]


def add_event(request_obj, event_type, *, actor=None, message="", metadata=None) -> RequestEvent:
    event = RequestEvent.objects.create(
        request=request_obj,
        event_type=event_type,
        actor=actor,
        message=message[:300],
        metadata=metadata or {},
    )
    return event


def notify_safely(*args, **kwargs) -> bool:
    try:
        from modules.notifications.services import notify

        return bool(notify(*args, **kwargs))
    except Exception:  # pragma: no cover - notification failure must not roll back
        logger.exception("Notification failed")
        return False


@transaction.atomic
def create_request(*, actor, data: dict, request=None, emergency: bool = False) -> BloodRequest:
    facility = Facility.objects.select_for_update().filter(id=data["facility"].id).first()
    if not facility or not facility.is_verified:
        raise DomainError("Select a verified hospital or blood bank.", code="facility_not_verified")
    if facility.facility_type not in {Facility.Type.HOSPITAL, Facility.Type.BLOOD_BANK}:
        raise DomainError("This facility cannot receive blood requests.", code="invalid_facility_type")

    if staff_membership(actor, facility) is None and not actor.has_role("patient", "volunteer", "super_admin", "regional_admin", "hospital_staff"):
        raise DomainError("Your account is not permitted to create blood requests.", code="request_not_permitted", status_code=403)
    if actor.has_role("hospital_staff") and staff_membership(actor, facility) is None:
        raise DomainError("Hospital staff can create requests only for their own facility.", code="facility_scope_denied", status_code=403)

    required_by = data["required_by"]
    if required_by <= timezone.now():
        raise DomainError("Required date must be in the future.", code="invalid_required_by")
    if required_by > timezone.now() + timedelta(days=30):
        raise DomainError("Requests can be scheduled at most 30 days ahead.", code="required_by_too_far")
    units = int(data["units_required"])
    if units > 20:
        raise DomainError("Maximum 20 units per request.", code="units_too_high")

    duplicates = BloodRequest.objects.filter(
        requester=actor,
        facility=facility,
        patient_reference=data["patient_reference"],
        component=data["component"],
        blood_group=data["blood_group"],
        status__in=OPEN_STATUSES,
        created_at__gte=timezone.now() - timedelta(hours=12),
    )
    if duplicates.exists():
        raise DomainError(
            "You already have a matching open request for this facility in the last 12 hours. Update or cancel it instead.",
            code="duplicate_request",
            status_code=409,
        )

    is_emergency = bool(emergency or data.get("is_emergency"))
    if is_emergency and not data.get("urgency") == BloodRequest.Urgency.CRITICAL:
        data = {**data, "urgency": BloodRequest.Urgency.CRITICAL}

    request_obj = BloodRequest.objects.create(
        requester=actor,
        facility=facility,
        patient_reference=data["patient_reference"],
        component=data["component"],
        blood_group=data["blood_group"],
        units_required=units,
        required_by=required_by,
        urgency=data["urgency"],
        description=data.get("description", ""),
        is_emergency=is_emergency,
        status=BloodRequest.Status.DRAFT,
        expires_at=timezone.now()
        + timedelta(hours=settings.SOS_DEFAULT_TTL_HOURS if is_emergency else settings.REQUEST_DEFAULT_TTL_HOURS),
    )
    add_event(request_obj, RequestEvent.EventType.CREATED, actor=actor, message="Request created as draft.")

    if not data.get("save_as_draft"):
        submit_request(request_obj, actor=actor, request=request, auto_verify=False)

    log_audit(
        actor=actor,
        action="request.created",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"component": request_obj.component, "group": request_obj.blood_group, "units": units, "emergency": is_emergency},
        request=request,
    )
    try:
        from modules.security.services import evaluate_request_risk

        evaluate_request_risk(request_obj, actor=actor)
    except Exception:  # pragma: no cover
        logger.exception("Risk evaluation failed")
    return request_obj


@transaction.atomic
def transition_request(request_obj: BloodRequest, to_status: str, *, actor, event_type: str, message: str = "", request=None) -> BloodRequest:
    locked = BloodRequest.objects.select_for_update().get(pk=request_obj.pk)
    if to_status == locked.status:
        return locked
    if to_status not in ALLOWED_TRANSITIONS.get(locked.status, set()):
        raise StateTransitionError(
            f"Cannot move request from {locked.status} to {to_status}.",
            code="invalid_state_transition",
        )
    locked.status = to_status
    if to_status in {BloodRequest.Status.FULFILLED, BloodRequest.Status.CANCELLED, BloodRequest.Status.EXPIRED, BloodRequest.Status.REJECTED}:
        locked.closed_at = timezone.now()
    locked.save(update_fields=["status", "closed_at", "updated_at"])
    add_event(locked, event_type, actor=actor, message=message)
    broadcast_request_event(locked)
    # Keep the caller's instance in sync so sequential workflow steps do not
    # operate on a stale in-memory status (the row is re-read under lock).
    request_obj.status = locked.status
    request_obj.closed_at = locked.closed_at
    request_obj.updated_at = locked.updated_at
    return locked


def submit_request(request_obj: BloodRequest, *, actor, request=None, auto_verify: bool = False) -> BloodRequest:
    if request_obj.requester != actor:
        raise DomainError("Only the requester can submit this request.", code="not_requester", status_code=403)
    if request_obj.status != BloodRequest.Status.DRAFT:
        raise StateTransitionError("Only drafts can be submitted.", code="not_draft")
    if not request_obj.expires_at:
        request_obj.expires_at = timezone.now() + timedelta(
            hours=settings.SOS_DEFAULT_TTL_HOURS if request_obj.is_emergency else settings.REQUEST_DEFAULT_TTL_HOURS
        )
        request_obj.save(update_fields=["expires_at"])
    transition_request(
        request_obj,
        BloodRequest.Status.SUBMITTED,
        actor=actor,
        event_type=RequestEvent.EventType.SUBMITTED,
        message="Submitted for facility verification." if not auto_verify else "Submitted.",
    )
    transition_request(
        request_obj,
        BloodRequest.Status.PENDING_VERIFICATION,
        actor=actor,
        event_type=RequestEvent.EventType.SUBMITTED,
        message="Awaiting verification by the selected facility.",
    )
    _notify_facility_staff(request_obj, "request.verification_needed", "A blood request needs verification")
    log_audit(
        actor=actor,
        action="request.submitted",
        entity_type="blood_request",
        entity_id=request_obj.id,
        request=request,
    )
    return request_obj


def verify_request(request_obj: BloodRequest, *, actor, note: str = "", request=None) -> BloodRequest:
    membership = staff_membership(actor, request_obj.facility)
    if not membership and not actor.has_role("super_admin", "regional_admin"):
        raise DomainError("Only staff of the selected facility can verify this request.", code="facility_scope_denied", status_code=403)
    if request_obj.requester_id == actor.id:
        raise DomainError("Requesters cannot verify their own requests.", code="self_verification_denied", status_code=403)
    if request_obj.verification_status == BloodRequest.VerificationStatus.VERIFIED:
        raise DomainError("This request is already verified.", code="already_verified", status_code=409)
    if request_obj.status not in {BloodRequest.Status.SUBMITTED, BloodRequest.Status.PENDING_VERIFICATION}:
        raise StateTransitionError("Only submitted requests can be verified.", code="not_verifiable")
    if not request_obj.facility.is_verified:
        raise DomainError("The facility itself is not verified.", code="facility_not_verified")

    request_obj.verification_status = BloodRequest.VerificationStatus.VERIFIED
    request_obj.verified_by = actor
    request_obj.verified_at = timezone.now()
    request_obj.save(update_fields=["verification_status", "verified_by", "verified_at", "updated_at"])
    transition_request(
        request_obj,
        BloodRequest.Status.VERIFIED,
        actor=actor,
        event_type=RequestEvent.EventType.VERIFIED,
        message=note or f"Verified by {request_obj.facility.name}.",
        request=request,
    )
    _notify_requester(request_obj, "request.verified", "Your blood request was verified")
    log_audit(
        actor=actor,
        action="request.verified",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"facility": str(request_obj.facility_id)},
        request=request,
    )
    if request_obj.is_emergency:
        _escalate_emergency(request_obj, actor=actor)
    return request_obj


def reject_request(request_obj: BloodRequest, *, actor, reason: str, request=None) -> BloodRequest:
    membership = staff_membership(actor, request_obj.facility)
    if not membership and not actor.has_role("super_admin", "regional_admin"):
        raise DomainError("Only staff of the selected facility can reject this request.", code="facility_scope_denied", status_code=403)
    if request_obj.status not in {BloodRequest.Status.SUBMITTED, BloodRequest.Status.PENDING_VERIFICATION}:
        raise StateTransitionError("Only unverified requests can be rejected.", code="not_rejectable")
    if not reason or len(reason.strip()) < 5:
        raise DomainError("Provide a rejection reason.", code="reason_required")
    request_obj.verification_status = BloodRequest.VerificationStatus.REJECTED
    request_obj.rejection_reason = reason.strip()[:300]
    request_obj.save(update_fields=["verification_status", "rejection_reason", "updated_at"])
    transition_request(
        request_obj,
        BloodRequest.Status.REJECTED,
        actor=actor,
        event_type=RequestEvent.EventType.REJECTED,
        message=reason.strip()[:300],
        request=request,
    )
    _notify_requester(request_obj, "request.rejected", "Your blood request could not be verified")
    log_audit(
        actor=actor,
        action="request.rejected",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"reason": reason[:200]},
        request=request,
    )
    return request_obj


def cancel_request(request_obj: BloodRequest, *, actor, reason: str = "", request=None) -> BloodRequest:
    is_requester = request_obj.requester_id == actor.id
    membership = staff_membership(actor, request_obj.facility)
    if not (is_requester or membership or actor.has_role("super_admin", "regional_admin")):
        raise DomainError("You cannot cancel this request.", code="cancel_denied", status_code=403)
    if not request_obj.is_open:
        raise StateTransitionError("This request is already closed.", code="request_closed")
    transition_request(
        request_obj,
        BloodRequest.Status.CANCELLED,
        actor=actor,
        event_type=RequestEvent.EventType.CANCELLED,
        message=(reason or "Request cancelled.")[:300],
        request=request,
    )
    DonorResponse.objects.filter(request=request_obj, status=DonorResponse.Status.INVITED).update(
        status=DonorResponse.Status.EXPIRED, updated_at=timezone.now()
    )
    for response in DonorResponse.objects.filter(request=request_obj, status=DonorResponse.Status.ACCEPTED).select_related("donor__user"):
        notify_safely(
            user=response.donor.user,
            notification_type="request.cancelled",
            title="Blood request cancelled",
            body=f"{request_obj.request_code} at {request_obj.facility.name} was cancelled.",
            data={"request_id": str(request_obj.id)},
            dedupe_key=f"cancel:{request_obj.id}:{response.donor_id}",
        )
    log_audit(actor=actor, action="request.cancelled", entity_type="blood_request", entity_id=request_obj.id, request=request)
    return request_obj


def respond_invitation(request_obj: BloodRequest, *, actor, decision: str, note: str = "", request=None) -> DonorResponse:
    from modules.donors.models import DonorProfile

    profile = DonorProfile.objects.filter(user=actor).first()
    if not profile:
        raise DomainError("Create a donor profile first.", code="donor_profile_missing", status_code=403)
    response = DonorResponse.objects.select_for_update().filter(request=request_obj, donor=profile).first()
    if not response:
        raise NotFoundError("You were not invited to this request.")
    if response.status != DonorResponse.Status.INVITED:
        raise DomainError("You have already responded to this invitation.", code="already_responded", status_code=409)
    if not request_obj.is_open:
        raise DomainError("This request is no longer open.", code="request_closed", status_code=409)
    if decision not in {"accept", "decline"}:
        raise DomainError("Decision must be accept or decline.", code="invalid_decision")
    if decision == "accept" and not profile.matching_consent:
        raise DomainError("Matching consent was withdrawn. Update your privacy settings.", code="consent_required", status_code=403)

    response.status = DonorResponse.Status.ACCEPTED if decision == "accept" else DonorResponse.Status.DECLINED
    response.note = note[:300]
    response.responded_at = timezone.now()
    response.save()
    event = RequestEvent.EventType.DONOR_ACCEPTED if decision == "accept" else RequestEvent.EventType.DONOR_DECLINED
    add_event(request_obj, event, actor=actor, message=f"Donor response: {decision}.")
    broadcast_request_event(request_obj)
    _notify_requester(
        request_obj,
        "request.donor_response",
        "A donor responded to your request",
        body=f"A donor has {'accepted' if decision == 'accept' else 'declined'} the invitation for {request_obj.request_code}.",
    )
    _notify_facility_staff(
        request_obj,
        "request.donor_response",
        "Donor response received",
        body=f"{request_obj.request_code}: donor {decision}ed.",
    )
    log_audit(
        actor=actor,
        action="request.donor_response",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"decision": decision},
        request=request,
    )
    return response


def mark_invited(request_obj: BloodRequest, *, actor, count: int, request=None) -> None:
    request_obj.refresh_from_db()
    if request_obj.status == BloodRequest.Status.MATCHING:
        transition_request(
            request_obj,
            BloodRequest.Status.DONORS_CONTACTED,
            actor=actor,
            event_type=RequestEvent.EventType.DONORS_INVITED,
            message=f"{count} consenting donor(s) invited.",
            request=request,
        )
    else:
        add_event(request_obj, RequestEvent.EventType.DONORS_INVITED, actor=actor, message=f"{count} additional donor(s) invited.")
    request_obj.last_broadcast_at = timezone.now()
    request_obj.broadcast_count += 1
    request_obj.save(update_fields=["last_broadcast_at", "broadcast_count", "updated_at"])


def record_fulfillment(request_obj: BloodRequest, *, actor, units: int, note: str = "", request=None) -> BloodRequest:
    if not staff_membership(actor, request_obj.facility) and not actor.has_role("super_admin", "regional_admin"):
        raise DomainError("Only facility staff can record fulfilment.", code="facility_scope_denied", status_code=403)
    if not isinstance(units, int) or units < 1:
        raise DomainError("Record at least one unit.", code="invalid_units")
    if not request_obj.is_open:
        raise StateTransitionError("This request is closed.", code="request_closed")
    if request_obj.verification_status != BloodRequest.VerificationStatus.VERIFIED:
        raise DomainError("Unverified requests cannot be fulfilled.", code="request_unverified")
    if units > request_obj.units_remaining:
        raise DomainError("Recorded units exceed the remaining requirement.", code="units_exceeded")

    request_obj.units_fulfilled += units
    to_status = (
        BloodRequest.Status.FULFILLED if request_obj.units_fulfilled >= request_obj.units_required else BloodRequest.Status.PARTIAL
    )
    request_obj.save(update_fields=["units_fulfilled", "updated_at"])
    transition_request(
        request_obj,
        to_status,
        actor=actor,
        event_type=RequestEvent.EventType.FULFILLED if to_status == BloodRequest.Status.FULFILLED else RequestEvent.EventType.PARTIALLY_FULFILLED,
        message=note or f"{units} unit(s) recorded as fulfilled.",
        request=request,
    )
    _notify_requester(
        request_obj,
        "request.fulfilled" if to_status == BloodRequest.Status.FULFILLED else "request.partially_fulfilled",
        "Blood request fulfilled" if to_status == BloodRequest.Status.FULFILLED else "Blood request partially fulfilled",
        body=f"{request_obj.request_code}: {request_obj.units_fulfilled}/{request_obj.units_required} units fulfilled.",
    )
    log_audit(
        actor=actor,
        action="request.fulfilled_units_recorded",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"units": units, "status": to_status},
        request=request,
    )
    return request_obj


def expire_requests() -> int:
    now = timezone.now()
    expired: list[BloodRequest] = []
    for request_obj in BloodRequest.objects.filter(status__in=OPEN_STATUSES, expires_at__lt=now):
        try:
            transition_request(
                request_obj,
                BloodRequest.Status.EXPIRED,
                actor=None,
                event_type=RequestEvent.EventType.EXPIRED,
                message="Request expired automatically.",
            )
            DonorResponse.objects.filter(request=request_obj, status=DonorResponse.Status.INVITED).update(
                status=DonorResponse.Status.EXPIRED
            )
            expired.append(request_obj)
        except Exception:  # pragma: no cover
            logger.exception("Failed to expire request %s", request_obj.id)
    return len(expired)


def visible_requests_for(user):
    qs = BloodRequest.objects.select_related("facility", "requester").prefetch_related("events")
    if user.has_role("super_admin", "regional_admin"):
        return qs
    facility_ids = list(
        user.facility_roles.filter(is_active=True).values_list("facility_id", flat=True)
    )
    q = Q(requester=user) | Q(assigned_coordinator=user) | Q(facility_id__in=facility_ids)
    profile = getattr(user, "donor_profile", None) if hasattr(user, "donor_profile") else None
    if profile:
        q |= Q(donor_responses__donor=profile)
    return qs.filter(q).distinct()


def can_view_request(user, request_obj) -> bool:
    if user.has_role("super_admin", "regional_admin"):
        return True
    if request_obj.requester_id == user.id or request_obj.assigned_coordinator_id == user.id:
        return True
    if staff_membership(user, request_obj.facility):
        return True
    return DonorResponse.objects.filter(request=request_obj, donor__user=user).exists()


def _notify_requester(request_obj, notification_type, title, body="", dedupe_key=None):
    notify_safely(
        user=request_obj.requester,
        notification_type=notification_type,
        title=title,
        body=body or f"{request_obj.request_code} · {request_obj.facility.name}",
        data={"request_id": str(request_obj.id)},
        priority="high" if request_obj.is_emergency else "normal",
        dedupe_key=dedupe_key or f"{notification_type}:{request_obj.id}",
    )


def _notify_facility_staff(request_obj, notification_type, title, body="", dedupe_key=None):
    from modules.facilities.models import FacilityStaff

    staff = FacilityStaff.objects.filter(facility=request_obj.facility, is_active=True).select_related("user")
    for membership in staff:
        notify_safely(
            user=membership.user,
            notification_type=notification_type,
            title=title,
            body=body or f"{request_obj.request_code} · {request_obj.blood_group} {request_obj.get_component_display()}",
            data={"request_id": str(request_obj.id)},
            priority="high" if request_obj.is_emergency else "normal",
            dedupe_key=f"{dedupe_key or notification_type}:{request_obj.id}:{membership.user_id}",
        )


def _escalate_emergency(request_obj, *, actor):
    add_event(
        request_obj,
        RequestEvent.EventType.ESCALATED,
        actor=actor,
        message="Emergency request verified and escalated to the coordination queue.",
    )
    _notify_facility_staff(
        request_obj,
        "emergency.verified",
        "Emergency request verified — action needed",
        body=f"{request_obj.request_code} needs donor matching now.",
        dedupe_key=f"emergency-verified:{request_obj.id}",
    )
