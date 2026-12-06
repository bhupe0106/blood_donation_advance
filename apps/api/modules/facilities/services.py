"""Facility services with strict institutional scoping."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from common.audit import log_audit
from common.exceptions import DomainError, NotFoundError
from modules.facilities.models import Facility, FacilityStaff, FacilityVerification


def staff_membership(user, facility) -> FacilityStaff | None:
    if not user or not user.is_authenticated:
        return None
    return FacilityStaff.objects.filter(user=user, facility=facility, is_active=True).first()


def user_facilities(user):
    if not user or not user.is_authenticated:
        return Facility.objects.none()
    return Facility.objects.filter(staff_members__user=user, staff_members__is_active=True).distinct()


def require_facility_staff(user, facility, *, manager_only: bool = False) -> FacilityStaff:
    membership = staff_membership(user, facility)
    if not membership:
        raise DomainError("You are not an active staff member of this facility.", code="facility_access_denied", status_code=403)
    if manager_only and membership.staff_role != FacilityStaff.StaffRole.MANAGER:
        from common.permissions import user_has_role

        if not user_has_role(user, "super_admin", "regional_admin"):
            raise DomainError("Only facility managers can perform this action.", code="facility_manager_required", status_code=403)
    return membership


@transaction.atomic
def create_facility(*, actor, data: dict, request=None) -> Facility:
    facility = Facility.objects.create(created_by=actor, **data)
    FacilityVerification.objects.create(
        facility=facility,
        status=FacilityVerification.Status.SUBMITTED,
        notes="Facility registered and awaiting verification.",
    )
    log_audit(
        actor=actor,
        action="facility.created",
        entity_type="facility",
        entity_id=facility.id,
        metadata={"name": facility.name, "type": facility.facility_type},
        request=request,
    )
    return facility


@transaction.atomic
def review_facility(*, facility: Facility, actor, status: str, notes: str = "", request=None) -> Facility:
    if status not in FacilityVerification.Status.values:
        raise DomainError("Invalid verification status.", code="invalid_status")
    facility.verification_status = status
    if status == FacilityVerification.Status.VERIFIED:
        facility.verified_at = timezone.now()
        facility.verified_by = actor
        facility.rejection_reason = ""
    elif status == FacilityVerification.Status.REJECTED:
        facility.rejection_reason = notes[:300]
    facility.save()
    FacilityVerification.objects.create(
        facility=facility,
        status=status,
        notes=notes,
        reviewed_by=actor,
    )
    log_audit(
        actor=actor,
        action="facility.verification_updated",
        entity_type="facility",
        entity_id=facility.id,
        metadata={"status": status},
        request=request,
    )
    return facility


@transaction.atomic
def add_staff(*, facility: Facility, actor, user, staff_role: str, request=None) -> FacilityStaff:
    if staff_role not in FacilityStaff.StaffRole.values:
        raise DomainError("Invalid staff role.", code="invalid_staff_role")
    if not facility.is_verified:
        raise DomainError("Add staff only to verified facilities.", code="facility_unverified")
    membership, created = FacilityStaff.objects.update_or_create(
        facility=facility,
        user=user,
        defaults={"staff_role": staff_role, "is_active": True, "added_by": actor},
    )
    # Ensure the linked user carries the matching platform role.
    from common.permissions import user_has_role
    from modules.accounts.services import assign_role

    needed_role = "blood_bank_staff" if facility.facility_type == Facility.Type.BLOOD_BANK else "hospital_staff"
    if not user_has_role(user, needed_role):
        assign_role(user, needed_role, actor=actor, request=request)
    log_audit(
        actor=actor,
        action="facility.staff_added" if created else "facility.staff_updated",
        entity_type="facility_staff",
        entity_id=membership.id,
        metadata={"facility": str(facility.id), "staff_role": staff_role},
        request=request,
    )
    return membership


def remove_staff(*, facility: Facility, actor, user, request=None) -> None:
    membership = FacilityStaff.objects.filter(facility=facility, user=user).first()
    if not membership:
        raise NotFoundError("Staff member not found.")
    membership.is_active = False
    membership.save(update_fields=["is_active"])
    log_audit(
        actor=actor,
        action="facility.staff_removed",
        entity_type="facility_staff",
        entity_id=membership.id,
        metadata={"facility": str(facility.id)},
        request=request,
    )
