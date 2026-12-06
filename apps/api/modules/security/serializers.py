from rest_framework import serializers

from modules.accounts.serializers import PublicUserSerializer
from modules.security.models import AbuseReport, AuditLog, RiskSignal


class RiskSignalSerializer(serializers.ModelSerializer):
    subject_user = PublicUserSerializer(read_only=True)
    request_code = serializers.CharField(source="request.request_code", read_only=True)
    reviewed_by = PublicUserSerializer(read_only=True)

    class Meta:
        model = RiskSignal
        fields = [
            "id",
            "subject_user",
            "request",
            "request_code",
            "signal_type",
            "severity",
            "score",
            "status",
            "explanation",
            "reviewed_by",
            "reviewed_at",
            "resolution_notes",
            "created_at",
        ]


class AbuseReportSerializer(serializers.ModelSerializer):
    reporter = PublicUserSerializer(read_only=True)
    reported_user = PublicUserSerializer(read_only=True)
    request_code = serializers.CharField(source="request.request_code", read_only=True)

    class Meta:
        model = AbuseReport
        fields = [
            "id",
            "reporter",
            "reported_user",
            "request",
            "request_code",
            "category",
            "description",
            "status",
            "resolution_notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "reporter", "status", "resolution_notes", "created_at", "updated_at", "request_code"]


class AbuseReportCreateSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=AbuseReport.Category.values)
    description = serializers.CharField(min_length=10, max_length=2000)
    request_id = serializers.UUIDField(required=False, allow_null=True)
    reported_user_id = serializers.UUIDField(required=False, allow_null=True)


class ReviewSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["reviewing", "confirmed", "dismissed", "investigating", "resolved"])
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class AuditLogSerializer(serializers.ModelSerializer):
    actor = PublicUserSerializer(read_only=True)

    class Meta:
        model = AuditLog
        fields = ["id", "actor", "action", "entity_type", "entity_id", "metadata", "ip_address", "request_id", "created_at"]
