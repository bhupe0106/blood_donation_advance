from rest_framework import serializers

from modules.appointments.models import Appointment
from modules.facilities.serializers import PublicFacilitySerializer


class AppointmentSerializer(serializers.ModelSerializer):
    facility = PublicFacilitySerializer(read_only=True)
    donor_name = serializers.SerializerMethodField()
    donor_blood_group = serializers.CharField(source="donor.blood_group", read_only=True)
    donor_id = serializers.UUIDField(source="donor.id", read_only=True)
    request_code = serializers.CharField(source="request.request_code", read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id",
            "donor_id",
            "donor_name",
            "donor_blood_group",
            "facility",
            "request",
            "request_code",
            "scheduled_at",
            "duration_minutes",
            "timezone_name",
            "status",
            "cancellation_reason",
            "reminder_sent_at",
            "created_at",
            "updated_at",
        ]

    def get_donor_name(self, obj) -> str:
        name = obj.donor.display_name or obj.donor.user.full_name
        parts = name.split()
        return name if len(parts) <= 1 else f"{parts[0]} {parts[-1][0]}."


class AppointmentCreateSerializer(serializers.Serializer):
    facility = serializers.UUIDField()
    scheduled_at = serializers.DateTimeField()
    request_id = serializers.UUIDField(required=False, allow_null=True)
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    donor_id = serializers.UUIDField(required=False)


class RescheduleSerializer(serializers.Serializer):
    scheduled_at = serializers.DateTimeField()


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)


class CompleteSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["donated", "deferred", "not_eligible"])
    component = serializers.ChoiceField(choices=["rbc", "plasma", "platelets", "whole_blood"], default="whole_blood")
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)
