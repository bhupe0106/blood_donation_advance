from rest_framework import serializers

from modules.accounts.serializers import PublicUserSerializer
from modules.facilities.models import Facility, FacilityStaff, FacilityVerification


class FacilitySerializer(serializers.ModelSerializer):
    is_verified = serializers.BooleanField(read_only=True)
    staff_count = serializers.SerializerMethodField()

    class Meta:
        model = Facility
        fields = [
            "id",
            "name",
            "registration_number",
            "facility_type",
            "description",
            "address_line",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "phone",
            "email",
            "website",
            "operating_hours",
            "verification_status",
            "is_verified",
            "is_active",
            "staff_count",
            "created_at",
        ]

    def get_staff_count(self, obj) -> int:
        return obj.staff_members.filter(is_active=True).count()


class PublicFacilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = [
            "id",
            "name",
            "facility_type",
            "address_line",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "phone",
            "operating_hours",
            "verification_status",
        ]


class FacilityCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = [
            "name",
            "registration_number",
            "facility_type",
            "description",
            "address_line",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "phone",
            "email",
            "website",
            "operating_hours",
        ]

    def validate_registration_number(self, value):
        if Facility.objects.filter(registration_number__iexact=value.strip()).exists():
            raise serializers.ValidationError("A facility with this registration number already exists.")
        return value.strip()


class FacilityStaffSerializer(serializers.ModelSerializer):
    user = PublicUserSerializer(read_only=True)
    user_id = serializers.UUIDField(write_only=True, required=False)
    email = serializers.EmailField(write_only=True, required=False)

    class Meta:
        model = FacilityStaff
        fields = ["id", "user", "user_id", "email", "staff_role", "is_active", "created_at"]

    def validate(self, attrs):
        if not attrs.get("user_id") and not attrs.get("email"):
            raise serializers.ValidationError({"email": "Provide the staff member's email or user ID."})
        return attrs


class FacilityVerificationSerializer(serializers.ModelSerializer):
    reviewed_by = PublicUserSerializer(read_only=True)

    class Meta:
        model = FacilityVerification
        fields = ["id", "status", "notes", "documents_reference", "reviewed_by", "created_at"]
