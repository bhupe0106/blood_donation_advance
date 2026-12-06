"""Matching services: geospatial candidate discovery, ranking, invitations."""
from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from common.audit import log_audit
from common.exceptions import DomainError, NotFoundError
from common.geo import bounding_box, compatible_donor_groups, haversine_km
from modules.blood_requests.models import BloodRequest, DonorResponse, RequestEvent
from modules.blood_requests.services import add_event, mark_invited, notify_safely, transition_request
from modules.donors.models import DonorProfile
from modules.facilities.services import require_facility_staff
from modules.matching.models import MatchingCandidate, MatchingRun
from modules.matching.scoring import score_candidate

logger = logging.getLogger(__name__)


def _postgis_distances(lat: float, lng: float, radius_km: float) -> dict[str, float] | None:
    """Use a PostGIS geography column when available (production).

    The column and GIST index are created by the optional PostGIS migration.
    Returns None when PostGIS is unavailable so the caller can use Haversine.
    """
    if connection.vendor != "postgresql":
        return None
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, ST_Distance(location, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography) / 1000.0
                FROM donors_donorprofile
                WHERE location IS NOT NULL
                  AND ST_DWithin(location, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s)
                """,
                [lng, lat, lng, lat, radius_km * 1000],
            )
            return {str(row[0]): round(float(row[1]), 2) for row in cursor.fetchall()}
    except Exception:
        logger.warning("PostGIS distance query unavailable; using Haversine fallback", exc_info=True)
        return None


def _haversine_distances(lat: float, lng: float, radius_km: float) -> dict[str, float]:
    min_lat, max_lat, min_lon, max_lon = bounding_box(lat, lng, radius_km)
    rows = DonorProfile.objects.filter(
        latitude__gte=Decimal(str(min_lat)),
        latitude__lte=Decimal(str(max_lat)),
        longitude__gte=Decimal(str(min_lon)),
        longitude__lte=Decimal(str(max_lon)),
    ).values_list("id", "latitude", "longitude")
    result = {}
    for donor_id, donor_lat, donor_lon in rows:
        distance = haversine_km(lat, lng, float(donor_lat), float(donor_lon))
        if distance <= radius_km:
            result[str(donor_id)] = distance
    return result


def _acceptance_rates(donor_ids) -> dict[str, float | None]:
    from django.db.models import Count, Q

    rows = (
        DonorResponse.objects.filter(donor_id__in=donor_ids)
        .exclude(status__in=[DonorResponse.Status.INVITED, DonorResponse.Status.EXPIRED])
        .values("donor_id")
        .annotate(
            total=Count("id"),
            accepted=Count("id", filter=Q(status__in=[DonorResponse.Status.ACCEPTED, DonorResponse.Status.COMPLETED])),
        )
    )
    return {str(row["donor_id"]): (row["accepted"] / row["total"] if row["total"] else None) for row in rows}


@transaction.atomic
def run_matching(request_obj: BloodRequest, *, actor, radius_km: int | None = None, limit: int = 30, request=None) -> MatchingRun:
    request_obj = BloodRequest.objects.select_for_update().select_related("facility").get(pk=request_obj.pk)
    if request_obj.verification_status != BloodRequest.VerificationStatus.VERIFIED:
        raise DomainError("Only verified requests can be matched.", code="request_unverified")
    if not request_obj.is_open:
        raise DomainError("This request is closed.", code="request_closed")
    if request_obj.facility.latitude is None or request_obj.facility.longitude is None:
        raise DomainError("The facility has no map location configured.", code="facility_no_location")

    radius = int(radius_km or settings.DEFAULT_MATCH_RADIUS_KM)
    if not 1 <= radius <= settings.MAX_MATCH_RADIUS_KM:
        raise DomainError(f"Radius must be between 1 and {settings.MAX_MATCH_RADIUS_KM} km.", code="invalid_radius")
    limit = max(1, min(int(limit), 50))
    lat = float(request_obj.facility.latitude)
    lng = float(request_obj.facility.longitude)

    distances = _postgis_distances(lat, lng, radius)
    method = "postgis"
    if distances is None:
        distances = _haversine_distances(lat, lng, radius)
        method = "haversine"

    today = timezone.localdate()
    interval_cutoff = today - timedelta(days=settings.DONOR_MIN_INTERVAL_DAYS)
    compatible = compatible_donor_groups(request_obj.component, request_obj.blood_group)
    already_invited = set(
        DonorResponse.objects.filter(request=request_obj).values_list("donor_id", flat=True)
    )

    candidates_qs = (
        DonorProfile.objects.select_related("user")
        .filter(
            id__in=[d for d in distances.keys()],
            blood_group__in=compatible,
            matching_consent=True,
            is_available=True,
            deactivated_at__isnull=True,
            user__is_active=True,
            user__is_suspended=False,
        )
        .exclude(id__in=already_invited)
        .filter(Q(last_donation_date__isnull=True) | Q(last_donation_date__lte=interval_cutoff))
    )

    pool = list(candidates_qs)
    acceptance = _acceptance_rates([p.id for p in pool])
    scored = []
    for profile in pool:
        distance = distances.get(str(profile.id))
        if distance is None:
            continue
        if distance > float(profile.donation_radius_km):
            continue
        result = score_candidate(
            distance_km=distance,
            radius_km=radius,
            exact_group_match=profile.blood_group == request_obj.blood_group,
            phone_verified=profile.user.is_phone_verified,
            interval_met=True,
            acceptance_rate=acceptance.get(str(profile.id)),
            completeness=profile.completion_score(),
            available=profile.is_available,
        )
        scored.append((profile, distance, result))

    scored.sort(key=lambda item: (-item[2].score, item[1], str(item[0].id)))
    scored = scored[:limit]

    run = MatchingRun.objects.create(
        request=request_obj,
        algorithm_version=settings.MATCHING_ALGORITHM_VERSION,
        radius_km=radius,
        candidate_count=len(scored),
        parameters={"distance_method": method, "compatible_groups": compatible, "limit": limit},
        created_by=actor,
    )
    for index, (profile, distance, result) in enumerate(scored, start=1):
        MatchingCandidate.objects.create(
            run=run,
            donor=profile,
            distance_km=Decimal(str(distance)),
            score=Decimal(str(result.score)),
            rank=index,
            explanation=result.factors,
        )

    if request_obj.status == BloodRequest.Status.VERIFIED:
        transition_request(
            request_obj,
            BloodRequest.Status.MATCHING,
            actor=actor,
            event_type=RequestEvent.EventType.MATCHING_STARTED,
            message=f"Matching run {settings.MATCHING_ALGORITHM_VERSION} found {len(scored)} candidate(s).",
            request=request,
        )
    else:
        add_event(
            request_obj,
            RequestEvent.EventType.MATCHING_STARTED,
            actor=actor,
            message=f"Additional matching run found {len(scored)} candidate(s).",
        )
    log_audit(
        actor=actor,
        action="matching.run_completed",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"run_id": str(run.id), "candidates": len(scored), "method": method},
        request=request,
    )
    return run


@transaction.atomic
def invite_candidates(run: MatchingRun, *, actor, candidate_ids: list[str], request=None) -> int:
    request_obj = BloodRequest.objects.select_for_update().select_related("facility").get(pk=run.request_id)
    if not request_obj.is_open:
        raise DomainError("This request is closed.", code="request_closed")
    if request_obj.verification_status != BloodRequest.VerificationStatus.VERIFIED:
        raise DomainError("Only verified requests can notify donors.", code="request_unverified")
    require_facility_staff(actor, request_obj.facility)
    if not request_obj.expires_at or request_obj.expires_at <= timezone.now():
        raise DomainError("This request has expired.", code="request_expired")

    candidates = (
        MatchingCandidate.objects.select_related("donor__user")
        .filter(run=run, id__in=candidate_ids)
        .order_by("rank")
    )
    if not candidates:
        raise NotFoundError("No matching candidates selected.")
    if len(candidates) > 50:
        raise DomainError("Select at most 50 candidates per invitation batch.", code="too_many_candidates")

    invited = 0
    for candidate in candidates:
        donor = candidate.donor
        donor.refresh_from_db()
        if not donor.matching_consent or not donor.is_available:
            continue
        response, created = DonorResponse.objects.get_or_create(
            request=request_obj,
            donor=donor,
            defaults={"status": DonorResponse.Status.INVITED, "match": candidate},
        )
        if not created:
            continue
        notified = notify_safely(
            user=donor.user,
            notification_type="request.emergency_invitation" if request_obj.is_emergency else "request.invitation",
            title=(
                f"Urgent: {request_obj.blood_group} {request_obj.get_component_display()} needed"
                if request_obj.is_emergency
                else f"Donation invitation: {request_obj.blood_group} {request_obj.get_component_display()}"
            ),
            body=(
                f"{request_obj.facility.name} has a verified request. "
                f"Approx. {candidate.distance_km} km from your area. Open LifeLink AI to respond."
            ),
            data={"request_id": str(request_obj.id), "response_id": str(response.id)},
            priority="critical" if request_obj.is_emergency else "high",
            dedupe_key=f"invite:{request_obj.id}:{donor.id}",
        )
        if notified:
            candidate.notified_at = timezone.now()
            candidate.save(update_fields=["notified_at"])
            invited += 1

    if invited:
        mark_invited(request_obj, actor=actor, count=invited, request=request)
    log_audit(
        actor=actor,
        action="matching.donors_invited",
        entity_type="blood_request",
        entity_id=request_obj.id,
        metadata={"invited": invited, "run_id": str(run.id)},
        request=request,
    )
    return invited


def latest_run_for(request_obj) -> MatchingRun | None:
    return MatchingRun.objects.filter(request=request_obj).order_by("-created_at").first()
