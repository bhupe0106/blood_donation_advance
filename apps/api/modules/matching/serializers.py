from rest_framework import serializers

from modules.matching.models import MatchingCandidate, MatchingRun


class MatchingCandidateSerializer(serializers.ModelSerializer):
    donor_id = serializers.UUIDField(source="donor.id", read_only=True)
    display_name = serializers.SerializerMethodField()
    blood_group = serializers.CharField(source="donor.blood_group", read_only=True)
    city = serializers.CharField(source="donor.city", read_only=True)
    contact_verified = serializers.BooleanField(source="donor.user.is_phone_verified", read_only=True)
    available = serializers.BooleanField(source="donor.is_available", read_only=True)

    class Meta:
        model = MatchingCandidate
        fields = [
            "id",
            "donor_id",
            "display_name",
            "blood_group",
            "city",
            "distance_km",
            "score",
            "rank",
            "explanation",
            "contact_verified",
            "available",
            "notified_at",
        ]

    def get_display_name(self, obj) -> str:
        name = obj.donor.display_name or obj.donor.user.full_name
        parts = name.split()
        return name if len(parts) <= 1 else f"{parts[0]} {parts[-1][0]}."


class MatchingRunSerializer(serializers.ModelSerializer):
    candidates = serializers.SerializerMethodField()
    algorithm = serializers.CharField(source="algorithm_version", read_only=True)

    class Meta:
        model = MatchingRun
        fields = [
            "id",
            "request",
            "algorithm",
            "status",
            "radius_km",
            "candidate_count",
            "parameters",
            "created_at",
            "candidates",
        ]

    def get_candidates(self, obj):
        if not self.context.get("include_candidates"):
            return []
        return MatchingCandidateSerializer(obj.candidates.select_related("donor__user"), many=True).data


class InviteSerializer(serializers.Serializer):
    candidate_ids = serializers.ListField(
        child=serializers.UUIDField(), min_length=1, max_length=50
    )
