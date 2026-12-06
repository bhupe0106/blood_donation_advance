"""Security, moderation and audit API."""
from __future__ import annotations

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.audit import log_audit
from common.exceptions import DomainError, NotFoundError
from common.permissions import IsAdminOrRegionalAdmin, IsSuperAdmin
from modules.accounts.models import LoginAttempt, User
from modules.blood_requests.models import BloodRequest
from modules.security.models import AbuseReport, AuditLog, RiskSignal
from modules.security.serializers import (
    AbuseReportCreateSerializer,
    AbuseReportSerializer,
    AuditLogSerializer,
    ReviewSerializer,
    RiskSignalSerializer,
)
from modules.security.services import create_abuse_report


class AbuseReportCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AbuseReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reported_user = None
        if data.get("reported_user_id"):
            reported_user = User.objects.filter(id=data["reported_user_id"]).first()
        request_obj = None
        if data.get("request_id"):
            request_obj = BloodRequest.objects.filter(id=data["request_id"]).first()
        report = create_abuse_report(
            reporter=request.user,
            category=data["category"],
            description=data["description"],
            request_obj=request_obj,
            reported_user=reported_user,
            request=request,
        )
        return Response(AbuseReportSerializer(report).data, status=status.HTTP_201_CREATED)


class MyAbuseReportsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        reports = AbuseReport.objects.filter(reporter=request.user)
        return Response(AbuseReportSerializer(reports, many=True).data)


class AdminAbuseReportListView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def get(self, request):
        qs = AbuseReport.objects.select_related("reporter", "reported_user", "request").order_by("-created_at")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(AbuseReportSerializer(page, many=True).data)


class AdminAbuseReportDetailView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def patch(self, request, report_id):
        report = AbuseReport.objects.filter(id=report_id).first()
        if not report:
            raise NotFoundError("Report not found.")
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report.status = serializer.validated_data["status"]
        report.resolution_notes = serializer.validated_data.get("notes", "")[:2000]
        report.reviewed_by = request.user
        report.save(update_fields=["status", "resolution_notes", "reviewed_by", "updated_at"])
        log_audit(
            actor=request.user,
            action="trust.abuse_report_reviewed",
            entity_type="abuse_report",
            entity_id=report.id,
            metadata={"status": report.status},
            request=request,
        )
        return Response(AbuseReportSerializer(report).data)


class RiskSignalListView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def get(self, request):
        qs = RiskSignal.objects.select_related("subject_user", "request", "reviewed_by").order_by("-created_at")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        if request.query_params.get("severity"):
            qs = qs.filter(severity=request.query_params["severity"])
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(RiskSignalSerializer(page, many=True).data)


class RiskSignalReviewView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def patch(self, request, signal_id):
        signal = RiskSignal.objects.select_related("subject_user").filter(id=signal_id).first()
        if not signal:
            raise NotFoundError("Risk signal not found.")
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        if new_status in {"resolved", "investigating"}:
            raise DomainError("Use reviewing, confirmed or dismissed for risk signals.", code="invalid_status")
        signal.status = new_status
        signal.resolution_notes = serializer.validated_data.get("notes", "")[:2000]
        signal.reviewed_by = request.user
        signal.reviewed_at = timezone.now()
        signal.save()
        log_audit(
            actor=request.user,
            action="trust.risk_signal_reviewed",
            entity_type="risk_signal",
            entity_id=signal.id,
            metadata={"status": signal.status},
            request=request,
        )
        return Response(RiskSignalSerializer(signal).data)


class ModerationQueueView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def get(self, request):
        return Response(
            {
                "open_risk_signals": RiskSignal.objects.filter(status__in=["open", "reviewing"]).count(),
                "high_severity_open": RiskSignal.objects.filter(status="open", severity="high").count(),
                "open_abuse_reports": AbuseReport.objects.filter(status__in=["open", "investigating"]).count(),
                "suspended_accounts": User.objects.filter(is_suspended=True).count(),
                "recent_failed_logins_24h": LoginAttempt.objects.filter(
                    successful=False, created_at__gte=timezone.now() - timedelta(hours=24)
                ).count(),
                "note": "Risk signals are decision support only. Human review is required before any action.",
            }
        )


class AuditLogListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = AuditLog.objects.select_related("actor").order_by("-created_at")
        action = request.query_params.get("action", "")
        if action:
            qs = qs.filter(action__icontains=action)
        entity_type = request.query_params.get("entity_type", "")
        if entity_type:
            qs = qs.filter(entity_type=entity_type)
        actor = request.query_params.get("actor", "")
        if actor:
            qs = qs.filter(actor__email__icontains=actor)
        search = request.query_params.get("search", "")
        if search:
            qs = qs.filter(Q(entity_id__icontains=search) | Q(action__icontains=search))
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(AuditLogSerializer(page, many=True).data)


class LoginAttemptListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = LoginAttempt.objects.filter(successful=False).order_by("-created_at")[:100]
        return Response(
            [
                {
                    "email": attempt.email,
                    "ip_address": attempt.ip_address,
                    "created_at": attempt.created_at,
                }
                for attempt in qs
            ]
        )
