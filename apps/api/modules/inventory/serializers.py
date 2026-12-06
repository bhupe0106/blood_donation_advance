from rest_framework import serializers

from common.geo import BLOOD_GROUPS
from modules.inventory.models import BloodUnit, InventoryMovement, StockReservation


class BloodUnitSerializer(serializers.ModelSerializer):
    is_expired = serializers.BooleanField(read_only=True)
    days_to_expiry = serializers.IntegerField(read_only=True)
    is_operationally_available = serializers.BooleanField(read_only=True)

    class Meta:
        model = BloodUnit
        fields = [
            "id",
            "unit_code",
            "facility",
            "component",
            "blood_group",
            "collection_date",
            "expiry_date",
            "processing_status",
            "testing_status",
            "storage_status",
            "reservation_status",
            "current_location",
            "traceability_reference",
            "notes",
            "is_expired",
            "days_to_expiry",
            "is_operationally_available",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "unit_code", "storage_status", "reservation_status", "created_at", "updated_at"]


class BloodUnitCreateSerializer(serializers.Serializer):
    component = serializers.ChoiceField(choices=BloodUnit.Component.values)
    blood_group = serializers.ChoiceField(choices=BLOOD_GROUPS)
    collection_date = serializers.DateField()
    expiry_date = serializers.DateField(required=False)
    processing_status = serializers.ChoiceField(choices=BloodUnit.ProcessingStatus.values, required=False)
    testing_status = serializers.ChoiceField(choices=BloodUnit.TestingStatus.values, required=False)
    current_location = serializers.CharField(max_length=120, required=False, allow_blank=True)
    traceability_reference = serializers.CharField(max_length=120, required=False, allow_blank=True)
    notes = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate_collection_date(self, value):
        from django.utils import timezone

        if value > timezone.localdate():
            raise serializers.ValidationError("Collection date cannot be in the future.")
        return value


class BloodUnitUpdateSerializer(serializers.Serializer):
    testing_status = serializers.ChoiceField(choices=BloodUnit.TestingStatus.values, required=False)
    processing_status = serializers.ChoiceField(choices=BloodUnit.ProcessingStatus.values, required=False)
    current_location = serializers.CharField(max_length=120, required=False, allow_blank=True)
    notes = serializers.CharField(max_length=300, required=False, allow_blank=True)
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)


class InventoryMovementSerializer(serializers.ModelSerializer):
    unit_code = serializers.CharField(source="unit.unit_code", read_only=True)
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = InventoryMovement
        fields = [
            "id",
            "unit",
            "unit_code",
            "facility",
            "movement_type",
            "from_status",
            "to_status",
            "actor_name",
            "reason",
            "metadata",
            "created_at",
        ]

    def get_actor_name(self, obj) -> str:
        return obj.actor.get_short_name() if obj.actor else "System"


class StockReservationSerializer(serializers.ModelSerializer):
    unit = BloodUnitSerializer(read_only=True)
    request_code = serializers.CharField(source="request.request_code", read_only=True)

    class Meta:
        model = StockReservation
        fields = ["id", "unit", "request", "request_code", "status", "expires_at", "released_at", "note", "created_at"]


class ReserveSerializer(serializers.Serializer):
    request_id = serializers.UUIDField()
    unit_ids = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=20)
    units = serializers.IntegerField(min_value=1, max_value=20, default=1)
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs.get("unit_ids") and len(attrs["unit_ids"]) > 20:
            raise serializers.ValidationError("Reserve at most 20 units at once.")
        return attrs


class DiscardSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=3, max_length=300)
