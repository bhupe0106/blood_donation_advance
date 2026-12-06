"""Explainable matching, compatibility rules and consent enforcement."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from common.geo import compatible_donor_groups, donor_can_donate
from common.exceptions import DomainError
from modules.blood_requests.models import BloodRequest, DonorResponse
from modules.blood_requests.services import create_request, respond_invitation, verify_request
from modules.matching.scoring import MAX_SCORE, score_candidate
from modules.matching.services import invite_candidates, run_matching
from tests.conftest import login

pytestmark = pytest.mark.django_db


def make_verified_request(facility, staff_user, patient, **overrides):
    data = {
        "facility": facility,
        "patient_reference": "REF-MATCH-01",
        "component": "rbc",
        "blood_group": "O+",
        "units_required": 2,
        "required_by": timezone.now() + timedelta(days=1),
        "urgency": "urgent",
        "description": "Matching test request.",
        "save_as_draft": False,
    }
    data.update(overrides)
    request_obj = create_request(actor=patient, data=data)
    verify_request(request_obj, actor=staff_user)
    request_obj.refresh_from_db()
    return request_obj


def test_component_specific_compatibility_rules():
    assert donor_can_donate("rbc", "O-", "A+") is True
    assert donor_can_donate("rbc", "AB+", "O+") is False
    assert donor_can_donate("plasma", "AB+", "O-") is True
    assert donor_can_donate("plasma", "O+", "A+") is False
    assert donor_can_donate("platelets", "A+", "A+") is True
    assert donor_can_donate("platelets", "O-", "A+") is False
    assert donor_can_donate("whole_blood", "B+", "AB+") is True
    assert donor_can_donate("unknown", "B+", "AB+") is False
    assert set(compatible_donor_groups("rbc", "O+")) == {"O+", "O-"}


def test_score_is_transparent_weighted_sum():
    result = score_candidate(
        distance_km=5,
        radius_km=30,
        exact_group_match=True,
        phone_verified=True,
        interval_met=True,
        acceptance_rate=0.5,
        completeness=80,
        available=True,
    )
    assert 0 < result.score <= MAX_SCORE
    assert round(sum(factor["points"] for factor in result.factors), 2) == result.score
    factors = {factor["factor"] for factor in result.factors}
    assert factors == {
        "blood_group",
        "distance",
        "availability",
        "contact_verification",
        "donation_interval",
        "response_history",
        "profile_quality",
    }
    exact = result.score
    compatible = score_candidate(
        distance_km=5,
        radius_km=30,
        exact_group_match=False,
        phone_verified=True,
        interval_met=True,
        acceptance_rate=0.5,
        completeness=80,
        available=True,
    ).score
    assert exact > compatible


def test_matching_filters_consent_availability_interval_and_distance(
    facility, staff, user_factory, donor_factory
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = make_verified_request(facility, hospital_user, patient)

    eligible = donor_factory(blood_group="O+", latitude="13.0500", longitude="80.2400")
    compatible = donor_factory(blood_group="O-", latitude="13.0700", longitude="80.2700")
    donor_factory(blood_group="AB+", latitude="13.0600", longitude="80.2500")  # incompatible for RBC O+
    donor_factory(blood_group="O+", latitude="13.0600", longitude="80.2500", available=False)
    donor_factory(blood_group="O+", latitude="13.0600", longitude="80.2500", consent=False)
    donor_factory(
        blood_group="O+",
        latitude="13.0600",
        longitude="80.2500",
        last_donation_date=timezone.localdate() - timedelta(days=10),
    )
    donor_factory(blood_group="O+", latitude="13.9000", longitude="80.9000")  # far away

    run = run_matching(request_obj, actor=hospital_user, radius_km=25)
    assert run.algorithm_version
    donor_ids = set(run.candidates.values_list("donor_id", flat=True))
    assert donor_ids == {eligible.id, compatible.id}
    assert run.candidate_count == 2
    assert run.parameters["distance_method"] in {"haversine", "postgis"}
    for candidate in run.candidates.all():
        assert candidate.explanation
        assert candidate.rank >= 1
    top = run.candidates.order_by("rank").first()
    assert top.donor_id == eligible.id  # exact group scores higher at similar distance

    request_obj.refresh_from_db()
    assert request_obj.status == BloodRequest.Status.MATCHING


def test_matching_requires_verified_request(facility, staff, user_factory, donor_factory):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    donor_factory()
    request_obj = create_request(
        actor=patient,
        data={
            "facility": facility,
            "patient_reference": "REF-UNVERIFIED",
            "component": "rbc",
            "blood_group": "O+",
            "units_required": 1,
            "required_by": timezone.now() + timedelta(days=1),
            "urgency": "routine",
            "save_as_draft": False,
        },
    )
    with pytest.raises(DomainError) as excinfo:
        run_matching(request_obj, actor=hospital_user)
    assert excinfo.value.default_code == "request_unverified"


def test_invitation_and_donor_acceptance(
    facility, staff, user_factory, donor_factory
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = make_verified_request(facility, hospital_user, patient)
    donor = donor_factory(blood_group="O+")
    run = run_matching(request_obj, actor=hospital_user, radius_km=25)
    candidate = run.candidates.get(donor=donor)

    invited = invite_candidates(run, actor=hospital_user, candidate_ids=[str(candidate.id)])
    assert invited == 1
    request_obj.refresh_from_db()
    assert request_obj.status == BloodRequest.Status.DONORS_CONTACTED
    response = DonorResponse.objects.get(request=request_obj, donor=donor)
    assert response.status == DonorResponse.Status.INVITED

    # Inviting again does not create duplicates.
    assert invite_candidates(run, actor=hospital_user, candidate_ids=[str(candidate.id)]) == 0

    accepted = respond_invitation(request_obj, actor=donor.user, decision="accept", note="On my way")
    assert accepted.status == DonorResponse.Status.ACCEPTED


def test_consent_withdrawal_blocks_acceptance_and_future_matching(
    facility, staff, user_factory, donor_factory
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = make_verified_request(facility, hospital_user, patient, patient_reference="REF-CONSENT")
    donor = donor_factory(blood_group="O+")
    run = run_matching(request_obj, actor=hospital_user, radius_km=25)
    candidate = run.candidates.get(donor=donor)
    invite_candidates(run, actor=hospital_user, candidate_ids=[str(candidate.id)])

    donor.matching_consent = False
    donor.consents.filter(consent_type="matching").update(granted=False, revoked_at=timezone.now())
    donor.save(update_fields=["matching_consent"])

    with pytest.raises(DomainError) as excinfo:
        respond_invitation(request_obj, actor=donor.user, decision="accept")
    assert excinfo.value.default_code == "consent_required"

    second = make_verified_request(
        facility, hospital_user, patient, patient_reference="REF-CONSENT-2", blood_group="O+"
    )
    second_run = run_matching(second, actor=hospital_user, radius_km=25)
    assert donor.id not in set(second_run.candidates.values_list("donor_id", flat=True))


def test_matching_api_enforces_facility_scope(
    api_client, facility, staff, user_factory, donor_factory
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    request_obj = make_verified_request(facility, hospital_user, patient)
    donor_factory()

    login(api_client, patient)
    denied = api_client.post(f"/api/v1/matches/requests/{request_obj.id}/run/", {}, format="json")
    assert denied.status_code == 403

    client = api_client.__class__()
    login(client, hospital_user)
    allowed = client.post(
        f"/api/v1/matches/requests/{request_obj.id}/run/", {"radius_km": 40}, format="json"
    )
    assert allowed.status_code == 201
    assert allowed.data["candidate_count"] >= 1
    assert len(allowed.data["candidates"]) == allowed.data["candidate_count"]
