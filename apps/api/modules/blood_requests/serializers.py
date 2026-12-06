"""Request serializers."""
from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from common.geo import BLOOD_GROUPS
from modules.accounts.serializers import PublicUserSerializer
from modules.blood_requests.models import BloodRequest, DonorResponse, RequestEvent
from modules.facilities.serializers import PublicFacilitySerializer


class RequestEventSerializer(serializers.ModelSerializer):
    actor = PublicUserSerializer(read_only=True)

    class Meta:
        model = RequestEvent
        fields = ["id", "event_type", "actor", "message", "metadata", "created_at"]


class BloodRequestListSerializer(serializers.ModelSerializer):
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    facility_city = serializers.CharField(source="facility.city", read_only=True)
    units_remaining = serializers.IntegerField(read_only=True)
    is_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = BloodRequest
        fields = [
            "id",
            "request_code",
            "facility",
            "facility_name",
            "facility_city",
            "component",
            "blood_group",
            "units_required",
            "units_fulfilled",
            "units_remaining",
            "required_by",
            "urgency",
            "status",
            "verification_status",
            "is_emergency",
            "is_open",
            "created_at",
            "updated_at",
        ]


class BloodRequestSerializer(serializers.ModelSerializer):
    facility = PublicFacilitySerializer(read_only=True)
    requester = PublicUserSerializer(read_only=True)
    verified_by = PublicUserSerializer(read_only=True)
    assigned_coordinator = PublicUserSerializer(read_only=True)
    events = serializers.SerializerMethodField()
    responses = serializers.SerializerMethodField()
    units_remaining = serializers.IntegerField(read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    can_verify = serializers.SerializerMethodField()

    class Meta:
        model = BloodRequest
        fields = [
            "id",
            "request_code",
            "requester",
            "facility",
            "patient_reference",
            "component",
            "blood_group",
            "units_required",
            "units_fulfilled",
            "units_remaining",
            "required_by",
            "urgency",
            "status",
            "description",
            "is_emergency",
            "verification_status",
            "verified_by",
            "verified_at",
            "rejection_reason",
            "assigned_coordinator",
            "expires_at",
            "last_broadcast_at",
            "broadcast_count",
            "is_open",
            "can_verify",
            "events",
            "responses",
            "created_at",
            "updated_at",
        ]

    def get_events(self, obj):
        events = obj.events.select_related("actor").all()[:100]
        return RequestEventSerializer(events, many=True).data

    def get_responses(self, obj):
        if not self.context.get("include_responses"):
            return []
        responses = obj.donor_responses.select_related("donor__user", "match").all()[:100]
        return DonorResponseSerializer(responses, many=True, context=self.context).data

    def get_can_verify(self, obj) -> bool:
        membership = self.context.get("membership")
        return bool(
            membership
            and obj.status in {BloodRequest.Status.SUBMITTED, BloodRequest.Status.PENDING_VERIFICATION}
            and obj.requester_id != self.context.get("viewer_id")
        )


class BloodRequestCreateSerializer(serializers.Serializer):
    facility = serializers.UUIDField()
    patient_reference = serializers.RegexField(
        r"^[A-Za-z0-9\-_/]{3,80}$",
        error_messages={"invalid": "Use an opaque reference (letters, numbers, dash) — not patient personal details."},
    )
    component = serializers.ChoiceField(choices=BloodRequest.Component.values)
    blood_group = serializers.ChoiceField(choices=BLOOD_GROUPS)
    units_required = serializers.IntegerField(min_value=1, max_value=20)
    required_by = serializers.DateTimeField()
    urgency = serializers.ChoiceField(choices=BloodRequest.Urgency.values, default=BloodRequest.Urgency.ROUTINE)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    save_as_draft = serializers.BooleanField(default=False)
    is_emergency = serializers.BooleanField(default=False)

    def validate_required_by(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Required date must be in the future.")
        return value

    def validate_patient_reference(self, value):
        banned = {"name", "patient", "test"}
        if value.strip().lower() in banned:
            raise serializers.ValidationError("Use your hospital's opaque reference, not a placeholder.")
        return value.strip()

    def validate_description(self, value):
        if value and any(token in value.lower() for token in ("aadhaar", "aadhar", "phone number", "email address")):
            raise serializers.ValidationError("Do not include personal identifiers. Use the hospital reference.")
        return value

    def validate_facility(self, value):
        from modules.facilities.models import Facility

        if not Facility.objects.filter(id=value).exists():
            raise serializers.ValidationError("Facility not found.")
        return value


class DonorResponseSerializer(serializers.ModelSerializer):
    donor_name = serializers.SerializerMethodField()
    donor_blood_group = serializers.CharField(source="donor.blood_group", read_only=True)
    donor_city = serializers.CharField(source="donor.city", read_only=True)
    distance_km = serializers.DecimalField(source="match.distance_km", max_digits=7, decimal_places=2, read_only=True)
    request = BloodRequestListSerializer(read_only=True)

    class Meta:
        model = DonorResponse
        fields = [
            "id",
            "request",
            "donor_name",
            "donor_blood_group",
            "donor_city",
            "distance_km",
            "status",
            "note",
            "responded_at",
            "created_at",
        ]

    def get_donor_name(self, obj) -> str:
        name = obj.donor.display_name or obj.donor.user.full_name
        parts = name.split()
        return name if len(parts) <= 1 else f"{parts[0]} {parts[-1][0]}."


class RespondSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["accept", "decline"])
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)


class RejectionSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=300)


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)


class FulfillSerializer(serializers.Serializer):
    units = serializers.IntegerField(min_value=1, max_value=20)
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)


class AssignCoordinatorSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()


class RequestUpdateSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    units_required = serializers.IntegerField(min_value=1, max_value=20, required=False)
    required_by = serializers.DateTimeField(required=False)
    urgency = serializers.ChoiceField(choices=BloodRequest.Urgency.values, required=False)
    patient_reference = serializers.CharField(max_length=80, required=False)
    blood_group = serializers.ChoiceField(choices=BLOOD_GROUPS, required=False)
    component = serializers.ChoiceField(choices=BloodRequest.Component.values, required=False)

    def validate_required_by(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Required date must be in the future.")
        return value
