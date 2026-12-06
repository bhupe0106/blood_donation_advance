"""Donor domain services."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from common.audit import log_audit
from common.exceptions import ConsentError, DomainError, NotFoundError
from modules.accounts.models import Role, User, UserRole
from modules.donors.models import DataSubjectRequest, DonorConsent, DonorProfile, ScreeningRecord

CONSENT_FIELDS = {
    DonorConsent.ConsentType.MATCHING: "matching_consent",
    DonorConsent.ConsentType.CONTACT_SHARING: "contact_sharing_consent",
}


def get_profile(user: User) -> DonorProfile | None:
    return DonorProfile.objects.filter(user=user).first()


def require_profile(user: User) -> DonorProfile:
    profile = get_profile(user)
    if not profile:
        raise NotFoundError("Create your donor profile to continue.", code="donor_profile_missing")
    return profile


@transaction.atomic
def create_profile(user: User, *, request=None) -> DonorProfile:
    if DonorProfile.objects.filter(user=user).exists():
        raise DomainError("Donor profile already exists.", code="profile_exists", status_code=409)
    if not user.is_email_verified:
        raise ConsentError("Verify your email before creating a donor profile.", code="email_unverified")
    role, _ = Role.objects.get_or_create(slug="donor", defaults={"name": "Blood donor"})
    UserRole.objects.get_or_create(user=user, role=role)
    profile = DonorProfile.objects.create(
        user=user,
        display_name=user.get_short_name(),
        city="",
    )
    record_consent(profile, DonorConsent.ConsentType.DATA_PROCESSING, granted=True, request=request)
    log_audit(actor=user, action="donor.profile_created", entity_type="donor_profile", entity_id=profile.id, request=request)
    return profile


def update_profile(profile: DonorProfile, data: dict, *, request=None) -> DonorProfile:
    allowed = {
        "display_name",
        "date_of_birth",
        "blood_group",
        "gender",
        "address_line",
        "city",
        "state",
        "pincode",
        "latitude",
        "longitude",
        "donation_radius_km",
        "is_available",
        "emergency_contact_name",
        "emergency_contact_phone",
    }
    for key, value in data.items():
        if key in allowed:
            setattr(profile, key, value)
    if profile.date_of_birth:
        age = profile.age or 0
        if age < settings.DONOR_MIN_AGE:
            raise DomainError(f"Donors must be at least {settings.DONOR_MIN_AGE}.", code="donor_underage")
        if age > settings.DONOR_MAX_AGE:
            raise DomainError(f"Donors must be {settings.DONOR_MAX_AGE} or younger to register online.", code="donor_overage")
    profile.save()
    log_audit(actor=profile.user, action="donor.profile_updated", entity_type="donor_profile", entity_id=profile.id, request=request)
    return profile


def record_consent(profile: DonorProfile, consent_type: str, *, granted: bool, version: str = "1.0", request=None) -> DonorConsent:
    if consent_type not in DonorConsent.ConsentType.values:
        raise DomainError("Unknown consent type.", code="invalid_consent_type")
    now = timezone.now()
    candidate = granted and consent_type == DonorConsent.ConsentType.MATCHING
    if candidate and not profile.is_profile_complete:
        raise ConsentError(
            "Complete your blood group, date of birth and location before enabling matching.",
            code="profile_incomplete",
        )
    if granted and consent_type == DonorConsent.ConsentType.CONTACT_SHARING and not profile.user.is_phone_verified:
        raise ConsentError("Verify your phone number before sharing contact details.", code="phone_unverified")

    consent = DonorConsent.objects.create(
        profile=profile,
        consent_type=consent_type,
        version=version,
        granted=granted,
        granted_at=now if granted else None,
        revoked_at=None if granted else now,
        ip_address=_ip(request),
    )
    field = CONSENT_FIELDS.get(consent_type)
    if field:
        setattr(profile, field, granted)
        profile.save(update_fields=[field])
    log_audit(
        actor=profile.user,
        action="donor.consent_updated",
        entity_type="donor_profile",
        entity_id=profile.id,
        metadata={"consent": consent_type, "granted": granted, "version": version},
        request=request,
    )
    return consent


def current_consent(profile: DonorProfile, consent_type: str) -> bool:
    latest = DonorConsent.objects.filter(profile=profile, consent_type=consent_type).order_by("-created_at").first()
    return bool(latest and latest.granted and latest.revoked_at is None)


def deactivate_profile(profile: DonorProfile, *, request=None) -> None:
    profile.is_available = False
    profile.matching_consent = False
    profile.contact_sharing_consent = False
    profile.deactivated_at = timezone.now()
    profile.save(update_fields=["is_available", "matching_consent", "contact_sharing_consent", "deactivated_at"])
    log_audit(actor=profile.user, action="donor.profile_deactivated", entity_type="donor_profile", entity_id=profile.id, request=request)


def submit_self_screen(profile: DonorProfile, answers: dict, *, request=None) -> ScreeningRecord:
    """Record informational self-screening. Does not determine eligibility."""
    if not isinstance(answers, dict) or not answers:
        raise DomainError("Answer at least one screening question.", code="screening_empty")
    positive_flags = [key for key, value in answers.items() if value is True and key != "feeling_well"]
    outcome = (
        ScreeningRecord.Outcome.FLAGS_REPORTED
        if positive_flags
        else ScreeningRecord.Outcome.NO_FLAGS_REPORTED
    )
    record = ScreeningRecord.objects.create(
        profile=profile,
        answers={str(k)[:80]: bool(v) for k, v in answers.items()},
        outcome=outcome,
        recorded_by=profile.user,
    )
    log_audit(
        actor=profile.user,
        action="donor.self_screen_submitted",
        entity_type="donor_profile",
        entity_id=profile.id,
        metadata={"outcome": outcome},
        request=request,
    )
    return record


def eligibility_milestones(profile: DonorProfile) -> dict:
    today = timezone.localdate()
    next_eligible = None
    if profile.last_donation_date:
        next_eligible = profile.last_donation_date + timedelta(days=settings.DONOR_MIN_INTERVAL_DAYS)
    badges = []
    count = profile.total_donations
    for threshold, name in ((1, "First donation"), (5, "Life saver"), (10, "Guardian"), (25, "Legend")):
        if count >= threshold:
            badges.append({"name": name, "threshold": threshold})
    return {
        "total_donations": count,
        "next_eligible_date": next_eligible.isoformat() if next_eligible else None,
        "is_interval_met": bool(not next_eligible or next_eligible <= today),
        "badges": badges,
        "disclaimer": "Interval guidance is informational. Final eligibility is determined by the collecting facility.",
    }


def request_data_export(profile: DonorProfile, *, request=None) -> dict:
    donations = [
        {
            "facility": d.facility.name,
            "component": d.component,
            "units": d.units,
            "donated_at": d.donated_at.isoformat(),
            "status": d.status,
        }
        for d in profile.donations.select_related("facility")[:200]
    ]
    consents = [
        {
            "type": c.consent_type,
            "granted": c.granted,
            "version": c.version,
            "created_at": c.created_at.isoformat(),
        }
        for c in profile.consents.all()[:200]
    ]
    log_audit(actor=profile.user, action="donor.data_export", entity_type="donor_profile", entity_id=profile.id, request=request)
    return {
        "generated_at": timezone.now().isoformat(),
        "account": {
            "email": profile.user.email,
            "full_name": profile.user.full_name,
            "phone": profile.user.phone,
            "preferred_language": profile.user.preferred_language,
        },
        "profile": {
            "display_name": profile.display_name,
            "date_of_birth": profile.date_of_birth.isoformat() if profile.date_of_birth else None,
            "blood_group": profile.blood_group,
            "city": profile.city,
            "state": profile.state,
            "total_donations": profile.total_donations,
            "last_donation_date": profile.last_donation_date.isoformat() if profile.last_donation_date else None,
        },
        "donations": donations,
        "consents": consents,
        "note": "Screening notes and clinical records held by facilities are released through the facility.",
    }


def create_deletion_request(user: User, reason: str = "", *, request=None) -> DataSubjectRequest:
    existing = DataSubjectRequest.objects.filter(
        user=user, request_type=DataSubjectRequest.Type.DELETION, status__in=["pending", "in_progress"]
    ).first()
    if existing:
        raise DomainError("A deletion request is already pending.", code="deletion_pending", status_code=409)
    record = DataSubjectRequest.objects.create(user=user, request_type=DataSubjectRequest.Type.DELETION, reason=reason[:1000])
    log_audit(actor=user, action="donor.deletion_requested", entity_type="data_subject_request", entity_id=record.id, request=request)
    return record


@transaction.atomic
def process_deletion_request(record: DataSubjectRequest, *, actor, approve: bool, notes: str = "", request=None) -> DataSubjectRequest:
    if record.status not in {"pending", "in_progress"}:
        raise DomainError("This request has already been processed.", code="already_processed", status_code=409)
    record.status = DataSubjectRequest.Status.COMPLETED if approve else DataSubjectRequest.Status.REJECTED
    record.resolution_notes = notes[:1000]
    record.processed_by = actor
    record.processed_at = timezone.now()
    record.save()
    if approve:
        user = record.user
        profile = get_profile(user)
        if profile:
            profile.is_available = False
            profile.matching_consent = False
            profile.contact_sharing_consent = False
            profile.latitude = None
            profile.longitude = None
            profile.city = ""
            profile.address_line = ""
            profile.emergency_contact_name = ""
            profile.emergency_contact_phone = ""
            profile.save()
        user.is_active = False
        user.is_suspended = True
        user.suspension_reason = "Account deletion processed"
        user.full_name = "Deleted user"
        user.phone = ""
        user.email = f"deleted-{user.id}@example.invalid"
        user.set_unusable_password()
        user.save()
    log_audit(
        actor=actor,
        action="privacy.deletion_processed",
        entity_type="data_subject_request",
        entity_id=record.id,
        metadata={"approved": approve},
        request=request,
    )
    return record


def _ip(request):
    if not request:
        return None
    from common.http import client_ip

    return client_ip(request)
