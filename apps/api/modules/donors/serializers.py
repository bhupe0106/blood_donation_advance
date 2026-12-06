"""Donor serializers with privacy-preserving projections."""
from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from common.geo import BLOOD_GROUPS
from modules.accounts.serializers import UserSerializer
from modules.donors.models import (
    DataSubjectRequest,
    DonationRecord,
    DonorConsent,
    DonorProfile,
    ScreeningRecord,
)


def mask_phone(phone: str) -> str:
    if not phone:
        return ""
    if len(phone) <= 4:
        return "••••"
    return f"{'•' * (len(phone) - 4)}{phone[-4:]}"


class DonorProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    age = serializers.IntegerField(read_only=True)
    completion_score = serializers.SerializerMethodField()
    is_profile_complete = serializers.BooleanField(read_only=True)
    current_consents = serializers.SerializerMethodField()

    class Meta:
        model = DonorProfile
        fields = [
            "id",
            "user",
            "display_name",
            "date_of_birth",
            "age",
            "blood_group",
            "gender",
            "address_line",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "donation_radius_km",
            "is_available",
            "last_donation_date",
            "total_donations",
            "matching_consent",
            "contact_sharing_consent",
            "verification_status",
            "emergency_contact_name",
            "emergency_contact_phone",
            "is_profile_complete",
            "completion_score",
            "current_consents",
            "created_at",
        ]

    def get_completion_score(self, obj) -> int:
        return obj.completion_score()

    def get_current_consents(self, obj) -> dict:
        latest = {}
        for consent in obj.consents.order_by("created_at"):
            latest[consent.consent_type] = consent.granted
        return latest


class DonorProfileCreateSerializer(serializers.Serializer):
    display_name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    blood_group = serializers.ChoiceField(choices=BLOOD_GROUPS, required=False, allow_blank=True)

    def validate_date_of_birth(self, value):
        if value:
            if value > timezone.localdate():
                raise serializers.ValidationError("Date of birth cannot be in the future.")
            years = (timezone.localdate() - value).days / 365.25
            if years < 18:
                raise serializers.ValidationError("You must be at least 18 to register as a donor.")
            if years > 65:
                raise serializers.ValidationError("Online donor registration is limited to age 65 and below.")
        return value


class DonorProfileUpdateSerializer(serializers.Serializer):
    display_name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    blood_group = serializers.ChoiceField(choices=BLOOD_GROUPS, required=False, allow_blank=True)
    gender = serializers.ChoiceField(
        choices=["female", "male", "other", "prefer_not_to_say", ""], required=False, allow_blank=True
    )
    address_line = serializers.CharField(max_length=240, required=False, allow_blank=True)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    state = serializers.CharField(max_length=100, required=False, allow_blank=True)
    pincode = serializers.RegexField(r"^\d{6}$", required=False, allow_blank=True)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True, min_value=-90, max_value=90)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True, min_value=-180, max_value=180)
    donation_radius_km = serializers.IntegerField(required=False, min_value=1, max_value=100)
    is_available = serializers.BooleanField(required=False)
    emergency_contact_name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    emergency_contact_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def validate(self, attrs):
        lat = attrs.get("latitude", serializers.empty)
        lng = attrs.get("longitude", serializers.empty)
        if (lat is serializers.empty) != (lng is serializers.empty):
            raise serializers.ValidationError("Provide both latitude and longitude, or neither.")
        return attrs


class PublicDonorSerializer(serializers.ModelSerializer):
    """Projection for verified facility staff. No exact coordinates."""

    display_name = serializers.SerializerMethodField()
    phone = serializers.SerializerMethodField()
    phone_verified = serializers.SerializerMethodField()
    interval_met = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = DonorProfile
        fields = [
            "id",
            "display_name",
            "blood_group",
            "city",
            "state",
            "is_available",
            "verification_status",
            "phone_verified",
            "phone",
            "contact_sharing_consent",
            "interval_met",
            "total_donations",
            "distance_km",
        ]

    def _name(self, obj) -> str:
        name = obj.display_name or obj.user.full_name
        parts = name.split()
        if len(parts) <= 1:
            return name
        return f"{parts[0]} {parts[-1][0]}."

    def get_display_name(self, obj) -> str:
        return self._name(obj)

    def get_phone_verified(self, obj) -> bool:
        return obj.user.is_phone_verified

    def get_phone(self, obj) -> str:
        if obj.contact_sharing_consent and obj.user.is_phone_verified:
            return obj.user.phone
        return mask_phone(obj.user.phone)

    def get_interval_met(self, obj) -> bool:
        from modules.donors.services import eligibility_milestones

        return eligibility_milestones(obj)["is_interval_met"]

    def get_distance_km(self, obj) -> float | None:
        return getattr(obj, "distance_km", None)


class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = DonorConsent
        fields = ["id", "consent_type", "version", "granted", "granted_at", "revoked_at", "created_at"]


class ConsentUpdateSerializer(serializers.Serializer):
    consent_type = serializers.ChoiceField(choices=DonorConsent.ConsentType.values)
    granted = serializers.BooleanField()
    version = serializers.CharField(max_length=20, default="1.0")


class SelfScreenSerializer(serializers.Serializer):
    feeling_well = serializers.BooleanField(required=False)
    recent_illness = serializers.BooleanField(required=False)
    antibiotics_last_7_days = serializers.BooleanField(required=False)
    recent_tattoo_or_piercing = serializers.BooleanField(required=False)
    recent_surgery = serializers.BooleanField(required=False)
    pregnant_or_recent_birth = serializers.BooleanField(required=False)
    low_haemoglobin_known = serializers.BooleanField(required=False)
    recent_travel_malaria_zone = serializers.BooleanField(required=False)
    on_medication = serializers.BooleanField(required=False)


class ScreeningRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScreeningRecord
        fields = ["id", "outcome", "answers", "created_at", "notes_private"]
        read_only_fields = ["id", "outcome", "created_at"]


class DonationRecordSerializer(serializers.ModelSerializer):
    facility_name = serializers.CharField(source="facility.name", read_only=True)

    class Meta:
        model = DonationRecord
        fields = ["id", "facility", "facility_name", "component", "units", "donated_at", "status", "created_at"]
        read_only_fields = ["id", "created_at", "status"]


class DataSubjectRequestSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = DataSubjectRequest
        fields = ["id", "user_email", "request_type", "reason", "status", "resolution_notes", "created_at", "processed_at"]
        read_only_fields = ["id", "status", "resolution_notes", "created_at", "processed_at", "user_email"]
