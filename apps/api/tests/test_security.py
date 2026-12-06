"""Trust rules, abuse reporting, audit immutability and moderation access."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from common.audit import log_audit
from modules.blood_requests.services import create_request
from modules.notifications.models import Notification
from modules.security.models import AbuseReport, RiskSignal
from modules.security.services import create_abuse_report, evaluate_request_risk
from tests.conftest import login

pytestmark = pytest.mark.django_db


def emergency_payload(facility, component="rbc", ref="REF-RISK-1"):
    return {
        "facility": facility,
        "patient_reference": ref,
        "component": component,
        "blood_group": "O+",
        "units_required": 1,
        "required_by": timezone.now() + timedelta(hours=6),
        "urgency": "critical",
        "description": "Synthetic emergency test request.",
        "save_as_draft": False,
    }


def test_repeated_emergency_creates_explainable_signal_without_auto_action(
    facility, user_factory
):
    admin = user_factory("super_admin")
    patient = user_factory("patient")
    create_request(actor=patient, data=emergency_payload(facility, "rbc", "REF-RISK-A"), emergency=True)
    second = create_request(
        actor=patient, data=emergency_payload(facility, "plasma", "REF-RISK-B"), emergency=True
    )
    signal = RiskSignal.objects.filter(signal_type="repeated_emergency", subject_user=patient).first()
    assert signal is not None
    assert signal.status == RiskSignal.Status.OPEN
    assert signal.explanation
    assert any(item["rule"] == "human_review" for item in signal.explanation)
    assert signal.request_id == second.id
    assert Notification.objects.filter(user=admin, data__risk_signal_id=str(signal.id)).exists()


def test_signals_are_deduplicated_per_open_subject_and_request(facility, user_factory):
    patient = user_factory("patient")
    create_request(
        actor=patient, data=emergency_payload(facility, "rbc", "REF-RISK-C"), emergency=True
    )
    second = create_request(
        actor=patient, data=emergency_payload(facility, "plasma", "REF-RISK-D"), emergency=True
    )
    before = RiskSignal.objects.filter(signal_type="repeated_emergency").count()
    evaluate_request_risk(second, actor=patient)
    assert RiskSignal.objects.filter(signal_type="repeated_emergency").count() == before


def test_new_account_critical_request_creates_low_severity_signal(facility, user_factory):
    user = user_factory("patient")
    request_obj = create_request(
        actor=user, data=emergency_payload(facility, ref="REF-NEW-ACCOUNT"), emergency=True
    )
    signal = RiskSignal.objects.filter(signal_type="new_account_critical_request").first()
    assert signal is not None
    assert signal.severity == RiskSignal.Severity.LOW
    assert signal.request_id == request_obj.id


def test_abuse_report_notifies_admins_without_accusation(user_factory):
    admin = user_factory("super_admin")
    reporter = user_factory("donor")
    reported = user_factory("patient")
    report = create_abuse_report(
        reporter=reporter,
        category=AbuseReport.Category.SUSPICIOUS_REQUEST,
        description="The request asked for money before donation.",
        reported_user=reported,
    )
    assert report.status == AbuseReport.Status.OPEN
    notification = Notification.objects.filter(user=admin).first()
    assert notification is not None
    assert notification.data["abuse_report_id"] == str(report.id)
    assert "Review" in notification.body


def test_audit_records_are_append_only(user_factory):
    user = user_factory("super_admin")
    event = log_audit(actor=user, action="test.event", entity_type="test", entity_id="1")
    assert event.pk
    with pytest.raises(PermissionError):
        event.action = "changed"
        event.save()
    with pytest.raises(PermissionError):
        event.delete()


def test_moderation_queue_is_admin_only(api_client, user_factory):
    patient = user_factory("patient")
    login(api_client, patient)
    assert api_client.get("/api/v1/security/admin/queue/").status_code == 403

    admin = user_factory("super_admin")
    client = api_client.__class__()
    login(client, admin)
    response = client.get("/api/v1/security/admin/queue/")
    assert response.status_code == 200
    assert "open_risk_signals" in response.data
    assert "human review" in response.data["note"].lower()


def test_public_stats_are_anonymous_and_live(api_client, facility):
    response = api_client.get("/api/v1/analytics/public/")
    assert response.status_code == 200
    assert response.data["verified_facilities"] >= 1
    assert response.data["data_source"] == "live"


def test_risk_signal_review_requires_admin(api_client, facility, user_factory):
    admin = user_factory("super_admin")
    patient = user_factory("patient")
    signal = RiskSignal.objects.create(
        subject_user=patient,
        signal_type="manual_test",
        severity=RiskSignal.Severity.MEDIUM,
        score=30,
        explanation=[{"rule": "manual", "detail": "test"}],
    )
    login(api_client, patient)
    denied = api_client.patch(f"/api/v1/security/admin/risk-signals/{signal.id}/", {"status": "dismissed"})
    assert denied.status_code == 403

    client = api_client.__class__()
    login(client, admin)
    reviewed = client.patch(
        f"/api/v1/security/admin/risk-signals/{signal.id}/",
        {"status": "dismissed", "notes": "Reviewed by test admin."},
        format="json",
    )
    assert reviewed.status_code == 200
    assert reviewed.data["status"] == "dismissed"
