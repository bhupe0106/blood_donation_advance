"""Explainable trust rules. No automatic bans or fraud accusations."""
from __future__ import annotations

import logging
from datetime import timedelta

from django.utils import timezone

from modules.security.models import AbuseReport, RiskSignal

logger = logging.getLogger(__name__)


def _create_signal(**kwargs):
    existing = RiskSignal.objects.filter(
        signal_type=kwargs["signal_type"],
        subject_user=kwargs.get("subject_user"),
        request=kwargs.get("request"),
        status__in=[RiskSignal.Status.OPEN, RiskSignal.Status.REVIEWING],
    ).exists()
    if existing:
        return None
    signal = RiskSignal.objects.create(**kwargs)
    label = str(signal.signal_type).replace("_", " ").capitalize()
    _notify_admins(
        title="Trust review needed",
        body=f"{label} · severity {signal.severity}. Review in the fraud queue.",
        data={"risk_signal_id": str(signal.id)},
        dedupe_key=f"risk:{signal.id}",
    )
    return signal


def _notify_admins(*, title: str, body: str, data: dict | None = None, dedupe_key: str = "") -> None:
    try:
        from modules.accounts.models import User
        from modules.notifications.services import notify

        admins = User.objects.filter(roles__slug__in=["super_admin", "regional_admin"], is_active=True).distinct()
        for admin in admins[:20]:
            notify(
                user=admin,
                notification_type="admin.risk_signal",
                title=title,
                body=body,
                data=data or {},
                priority="high",
                dedupe_key=f"{dedupe_key}:{admin.id}" if dedupe_key else "",
            )
    except Exception:  # pragma: no cover
        logger.exception("Admin risk notification failed")


def evaluate_request_risk(request_obj, *, actor) -> list[RiskSignal]:
    signals = []
    since = timezone.now() - timedelta(hours=24)
    recent_critical = (
        request_obj.__class__.objects.filter(
            requester=actor, urgency="critical", created_at__gte=since
        ).count()
        if request_obj
        else 0
    )
    if request_obj and request_obj.is_emergency and recent_critical >= 2:
        signal = _create_signal(
            subject_user=actor,
            request=request_obj,
            signal_type="repeated_emergency",
            severity=RiskSignal.Severity.MEDIUM,
            score=40,
            explanation=[
                {"rule": "repeated_emergency", "detail": f"{recent_critical} critical requests in 24 hours"},
                {"rule": "human_review", "detail": "No automatic action has been taken; a coordinator will review."},
            ],
        )
        if signal:
            signals.append(signal)

    if request_obj and request_obj.urgency == "critical" and actor and actor.date_joined > timezone.now() - timedelta(hours=24):
        signal = _create_signal(
            subject_user=actor,
            request=request_obj,
            signal_type="new_account_critical_request",
            severity=RiskSignal.Severity.LOW,
            score=20,
            explanation=[
                {"rule": "new_account", "detail": "Account created within the last 24 hours"},
                {"rule": "emergency_request", "detail": "Critical request submitted"},
            ],
        )
        if signal:
            signals.append(signal)

    if actor:
        total = request_obj.__class__.objects.filter(requester=actor).count() if request_obj else 0
        cancelled = (
            request_obj.__class__.objects.filter(requester=actor, status="cancelled").count() if request_obj else 0
        )
        if total >= 4 and cancelled / total >= 0.5:
            signal = _create_signal(
                subject_user=actor,
                request=request_obj,
                signal_type="high_cancellation_rate",
                severity=RiskSignal.Severity.LOW,
                score=15,
                explanation=[
                    {"rule": "cancellation_rate", "detail": f"{cancelled}/{total} requests cancelled"},
                ],
            )
            if signal:
                signals.append(signal)
    return signals


def evaluate_sos_frequency(user, request_obj) -> RiskSignal | None:
    since = timezone.now() - timedelta(hours=24)
    count = request_obj.__class__.objects.filter(requester=user, is_emergency=True, created_at__gte=since).count()
    if count <= 2:
        return None
    return _create_signal(
        subject_user=user,
        request=request_obj,
        signal_type="sos_frequency",
        severity=RiskSignal.Severity.HIGH,
        score=60,
        explanation=[
            {"rule": "sos_frequency", "detail": f"{count} emergency requests in 24 hours"},
            {"rule": "safeguard", "detail": "Notifications are throttled; human review required."},
        ],
    )


def create_abuse_report(*, reporter, category: str, description: str, request_obj=None, reported_user=None, request=None):
    from common.audit import log_audit

    report = AbuseReport.objects.create(
        reporter=reporter,
        reported_user=reported_user,
        request=request_obj,
        category=category,
        description=description[:2000],
    )
    log_audit(
        actor=reporter,
        action="trust.abuse_reported",
        entity_type="abuse_report",
        entity_id=report.id,
        metadata={"category": category},
        request=request,
    )
    _notify_admins(
        title="Abuse report needs review",
        body=f"{report.get_category_display()} · submitted by a platform user. Review in the moderation queue.",
        data={"abuse_report_id": str(report.id)},
        dedupe_key=f"abuse:{report.id}",
    )
    return report
