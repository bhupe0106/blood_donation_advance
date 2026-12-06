"""Blood request lifecycle, validation and facility scoping."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from modules.blood_requests.models import BloodRequest, RequestEvent
from modules.blood_requests.services import create_request
from tests.conftest import login

pytestmark = pytest.mark.django_db


def test_create_request_enters_pending_verification(
    api_client, user_factory, facility, staff, request_payload
):
    patient = user_factory("patient")
    login(api_client, patient)
    response = api_client.post("/api/v1/requests/", request_payload(), format="json")
    assert response.status_code == 201
    assert response.data["status"] == BloodRequest.Status.PENDING_VERIFICATION
    assert response.data["verification_status"] == "pending"
    assert RequestEvent.objects.filter(request_id=response.data["id"]).count() >= 3


def test_request_validation_rejects_past_date_and_pii(
    api_client, user_factory, facility, request_payload
):
    patient = user_factory("patient")
    login(api_client, patient)
    past = api_client.post(
        "/api/v1/requests/",
        request_payload(required_by=(timezone.now() - timedelta(minutes=1)).isoformat()),
        format="json",
    )
    assert past.status_code == 400
    pii = api_client.post(
        "/api/v1/requests/",
        request_payload(description="Patient name and Aadhaar 1234 5678 9012"),
        format="json",
    )
    assert pii.status_code == 400
    bad_ref = api_client.post(
        "/api/v1/requests/", request_payload(patient_reference="patient"), format="json"
    )
    assert bad_ref.status_code == 400


def test_duplicate_open_request_is_blocked(api_client, user_factory, facility, request_payload):
    patient = user_factory("patient")
    login(api_client, patient)
    payload = request_payload()
    assert api_client.post("/api/v1/requests/", payload, format="json").status_code == 201
    duplicate = api_client.post("/api/v1/requests/", payload, format="json")
    assert duplicate.status_code == 409
    assert duplicate.data["error"]["code"] == "duplicate_request"


def test_facility_staff_verifies_request(api_client, user_factory, facility, staff, request_payload):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    login(api_client, patient)
    created = api_client.post("/api/v1/requests/", request_payload(), format="json")
    assert created.status_code == 201

    other = api_client.__class__()
    login(other, hospital_user)
    verified = other.post(f"/api/v1/requests/{created.data['id']}/verify/", {"note": "Checked"}, format="json")
    assert verified.status_code == 200
    assert verified.data["status"] == BloodRequest.Status.VERIFIED
    assert verified.data["verification_status"] == "verified"
    assert str(verified.data["verified_by"]["id"]) == str(hospital_user.id)


def test_staff_cannot_verify_other_facility_request(
    api_client, user_factory, facility_factory, staff, request_payload
):
    own = facility_factory()
    other = facility_factory()
    hospital_user = staff(own)
    patient = user_factory("patient")
    login(api_client, patient)
    created = api_client.post(
        "/api/v1/requests/", request_payload(facility=str(other.id)), format="json"
    )
    assert created.status_code == 201

    client = api_client.__class__()
    login(client, hospital_user)
    response = client.post(f"/api/v1/requests/{created.data['id']}/verify/", {}, format="json")
    assert response.status_code == 403
    assert response.data["error"]["code"] == "facility_scope_denied"


def test_requester_cannot_verify_own_request_even_as_staff(
    api_client, user_factory, facility, staff, request_payload
):
    hospital_user = staff(facility)
    login(api_client, hospital_user)
    created = api_client.post("/api/v1/requests/", request_payload(), format="json")
    assert created.status_code == 201
    response = api_client.post(f"/api/v1/requests/{created.data['id']}/verify/", {}, format="json")
    assert response.status_code == 403
    assert response.data["error"]["code"] == "self_verification_denied"


def test_reject_requires_reason(api_client, user_factory, facility, staff, request_payload):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    login(api_client, patient)
    created = api_client.post("/api/v1/requests/", request_payload(), format="json")
    other = api_client.__class__()
    login(other, hospital_user)
    invalid = other.post(f"/api/v1/requests/{created.data['id']}/reject/", {"reason": "no"}, format="json")
    assert invalid.status_code == 400
    rejected = other.post(
        f"/api/v1/requests/{created.data['id']}/reject/",
        {"reason": "Duplicate request already covered by another hospital."},
        format="json",
    )
    assert rejected.status_code == 200
    assert rejected.data["status"] == BloodRequest.Status.REJECTED


def test_fulfilment_progression_and_over_fulfilment_guard(
    api_client, user_factory, facility, staff, request_payload
):
    hospital_user = staff(facility)
    patient = user_factory("patient")
    login(api_client, patient)
    created = api_client.post("/api/v1/requests/", request_payload(units_required=2), format="json")
    other = api_client.__class__()
    login(other, hospital_user)
    other.post(f"/api/v1/requests/{created.data['id']}/verify/", {}, format="json")

    too_many = other.post(
        f"/api/v1/requests/{created.data['id']}/fulfill/", {"units": 3}, format="json"
    )
    assert too_many.status_code == 400
    partial = other.post(
        f"/api/v1/requests/{created.data['id']}/fulfill/", {"units": 1, "note": "First unit"}, format="json"
    )
    assert partial.status_code == 200
    assert partial.data["status"] == BloodRequest.Status.PARTIAL
    complete = other.post(
        f"/api/v1/requests/{created.data['id']}/fulfill/", {"units": 1}, format="json"
    )
    assert complete.status_code == 200
    assert complete.data["status"] == BloodRequest.Status.FULFILLED
    assert complete.data["units_remaining"] == 0

    closed = other.post(
        f"/api/v1/requests/{created.data['id']}/fulfill/", {"units": 1}, format="json"
    )
    assert closed.status_code == 409


def test_requester_can_cancel_open_request(api_client, user_factory, facility, request_payload):
    patient = user_factory("patient")
    login(api_client, patient)
    created = api_client.post("/api/v1/requests/", request_payload(), format="json")
    response = api_client.post(
        f"/api/v1/requests/{created.data['id']}/cancel/", {"reason": "No longer needed"}, format="json"
    )
    assert response.status_code == 200
    assert response.data["status"] == BloodRequest.Status.CANCELLED


def test_emergency_sos_is_critical_and_requires_verification(
    api_client, user_factory, facility, request_payload
):
    patient = user_factory("patient")
    login(api_client, patient)
    response = api_client.post("/api/v1/requests/sos/", request_payload(), format="json")
    assert response.status_code == 201
    body = response.data["request"]
    assert body["is_emergency"] is True
    assert body["urgency"] == "critical"
    assert body["verification_status"] == "pending"
    assert "emergency" in response.data["message"].lower()


def test_only_requester_and_staff_can_view_request(
    api_client, user_factory, facility, staff, request_payload
):
    patient = user_factory("patient")
    stranger = user_factory("patient")
    hospital_user = staff(facility)
    login(api_client, patient)
    created = api_client.post("/api/v1/requests/", request_payload(), format="json")
    request_id = created.data["id"]

    stranger_client = api_client.__class__()
    login(stranger_client, stranger)
    denied = stranger_client.get(f"/api/v1/requests/{request_id}/")
    assert denied.status_code == 403

    staff_client = api_client.__class__()
    login(staff_client, hospital_user)
    allowed = staff_client.get(f"/api/v1/requests/{request_id}/")
    assert allowed.status_code == 200


def test_list_is_scoped_to_user(facility, user_factory, staff):
    patient_a = user_factory("patient")
    patient_b = user_factory("patient")
    hospital_user = staff(facility)
    req_a = create_request(
        actor=patient_a,
        data={
            "facility": facility,
            "patient_reference": "REF-A",
            "component": "rbc",
            "blood_group": "O+",
            "units_required": 1,
            "required_by": timezone.now() + timedelta(days=1),
            "urgency": "routine",
            "save_as_draft": False,
        },
    )
    req_b = create_request(
        actor=patient_b,
        data={
            "facility": facility,
            "patient_reference": "REF-B",
            "component": "plasma",
            "blood_group": "A+",
            "units_required": 1,
            "required_by": timezone.now() + timedelta(days=1),
            "urgency": "routine",
            "save_as_draft": False,
        },
    )
    from modules.blood_requests.services import visible_requests_for

    assert set(visible_requests_for(patient_a).values_list("id", flat=True)) == {req_a.id}
    assert req_a.id in set(visible_requests_for(hospital_user).values_list("id", flat=True))
    assert req_b.id in set(visible_requests_for(hospital_user).values_list("id", flat=True))


def test_unverified_facility_cannot_receive_requests(user_factory, facility_factory):
    from common.exceptions import DomainError

    facility = facility_factory(verified=False)
    patient = user_factory("patient")
    with pytest.raises(DomainError) as excinfo:
        create_request(
            actor=patient,
            data={
                "facility": facility,
                "patient_reference": "REF-X",
                "component": "rbc",
                "blood_group": "O+",
                "units_required": 1,
                "required_by": timezone.now() + timedelta(days=1),
                "urgency": "routine",
                "save_as_draft": False,
            },
        )
    assert excinfo.value.default_code == "facility_not_verified"
