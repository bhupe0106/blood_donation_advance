"""Donor API views."""
from __future__ import annotations

from decimal import Decimal

from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import DomainError, NotFoundError
from common.geo import bounding_box, haversine_km
from common.permissions import IsSuperAdmin, user_has_role
from modules.donors.models import DataSubjectRequest, DonationRecord, DonorProfile
from modules.donors.serializers import (
    ConsentSerializer,
    ConsentUpdateSerializer,
    DataSubjectRequestSerializer,
    DonationRecordSerializer,
    DonorProfileCreateSerializer,
    DonorProfileSerializer,
    DonorProfileUpdateSerializer,
    PublicDonorSerializer,
    ScreeningRecordSerializer,
    SelfScreenSerializer,
)
from modules.donors.services import (
    create_deletion_request,
    create_profile,
    deactivate_profile,
    eligibility_milestones,
    get_profile,
    process_deletion_request,
    record_consent,
    request_data_export,
    require_profile,
    submit_self_screen,
    update_profile,
)
from modules.facilities.models import Facility
from modules.facilities.serializers import PublicFacilitySerializer


class IsDonorDirectoryViewer(IsAuthenticated):
    message = "Only verified facility staff can browse the donor directory."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and user_has_role(
            request.user, "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin"
        )


class DonorMeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = get_profile(request.user)
        if not profile:
            raise NotFoundError("Create your donor profile to continue.", code="donor_profile_missing")
        return Response(DonorProfileSerializer(profile).data)

    def post(self, request):
        serializer = DonorProfileCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = create_profile(request.user, request=request)
        if serializer.validated_data:
            profile = update_profile(profile, serializer.validated_data, request=request)
        return Response(DonorProfileSerializer(profile).data, status=status.HTTP_201_CREATED)

    def patch(self, request):
        profile = require_profile(request.user)
        serializer = DonorProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("is_available") and not profile.matching_consent:
            raise DomainError("Grant matching consent before setting availability.", code="consent_required")
        profile = update_profile(profile, serializer.validated_data, request=request)
        return Response(DonorProfileSerializer(profile).data)

    def delete(self, request):
        profile = require_profile(request.user)
        deactivate_profile(profile, request=request)
        return Response({"message": "Donor profile deactivated. You can reactivate later."})


class AvailabilityView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile = require_profile(request.user)
        available = request.data.get("is_available")
        if not isinstance(available, bool):
            raise DomainError("is_available must be true or false.", code="invalid_availability")
        if available and not profile.matching_consent:
            raise DomainError("Grant matching consent before becoming available.", code="consent_required")
        profile.is_available = available
        radius = request.data.get("donation_radius_km")
        if radius is not None:
            try:
                radius = int(radius)
            except (TypeError, ValueError) as exc:
                raise DomainError("Radius must be a number.", code="invalid_radius") from exc
            if not 1 <= radius <= 100:
                raise DomainError("Radius must be between 1 and 100 km.", code="invalid_radius")
            profile.donation_radius_km = radius
        profile.save(update_fields=["is_available", "donation_radius_km", "updated_at"])
        return Response(DonorProfileSerializer(profile).data)


class ConsentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = require_profile(request.user)
        consents = profile.consents.all()[:100]
        return Response(ConsentSerializer(consents, many=True).data)

    def post(self, request):
        profile = require_profile(request.user)
        serializer = ConsentUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        consent = record_consent(
            profile,
            serializer.validated_data["consent_type"],
            granted=serializer.validated_data["granted"],
            version=serializer.validated_data["version"],
            request=request,
        )
        return Response({"consent": ConsentSerializer(consent).data, "profile": DonorProfileSerializer(profile).data})


class SelfScreenView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile = require_profile(request.user)
        serializer = SelfScreenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = submit_self_screen(profile, serializer.validated_data, request=request)
        return Response(
            {
                "screening": ScreeningRecordSerializer(record).data,
                "message": (
                    "This self-assessment is informational only and does not confirm eligibility. "
                    "A qualified clinician at the donation facility makes the final decision."
                ),
                "seek_urgent_care": bool(record.outcome == "flags_reported"),
            },
            status=status.HTTP_201_CREATED,
        )


class DonationHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = require_profile(request.user)
        donations = DonationRecord.objects.filter(profile=profile).select_related("facility")
        return Response(DonationRecordSerializer(donations, many=True).data)


class MilestonesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = require_profile(request.user)
        return Response(eligibility_milestones(profile))


class DataExportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = require_profile(request.user)
        return Response(request_data_export(profile, request=request))


class DeletionRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        records = DataSubjectRequest.objects.filter(user=request.user)
        return Response(DataSubjectRequestSerializer(records, many=True).data)

    def post(self, request):
        record = create_deletion_request(request.user, request.data.get("reason", ""), request=request)
        return Response(DataSubjectRequestSerializer(record).data, status=status.HTTP_201_CREATED)


class AdminDataSubjectRequestListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = DataSubjectRequest.objects.select_related("user").order_by("-created_at")
        status_filter = request.query_params.get("status", "")
        if status_filter:
            qs = qs.filter(status=status_filter)
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(DataSubjectRequestSerializer(page, many=True).data)


class AdminDataSubjectRequestDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def patch(self, request, request_id):
        record = DataSubjectRequest.objects.filter(id=request_id).first()
        if not record:
            raise NotFoundError("Request not found.")
        approve = request.data.get("approve")
        if not isinstance(approve, bool):
            raise DomainError("approve must be true or false.", code="invalid_action")
        record = process_deletion_request(
            record,
            actor=request.user,
            approve=approve,
            notes=request.data.get("notes", ""),
            request=request,
        )
        return Response(DataSubjectRequestSerializer(record).data)


class NearbyFacilitiesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            lat = float(request.query_params["lat"])
            lng = float(request.query_params["lng"])
        except (KeyError, ValueError) as exc:
            raise DomainError("Provide valid lat and lng query parameters.", code="invalid_coordinates") from exc
        try:
            radius = min(float(request.query_params.get("radius_km", "25")), 100)
        except ValueError:
            radius = 25
        min_lat, max_lat, min_lon, max_lon = bounding_box(lat, lng, radius)
        facilities = Facility.objects.filter(
            verification_status=Facility.VerificationStatus.VERIFIED,
            is_active=True,
            latitude__gte=Decimal(str(min_lat)),
            latitude__lte=Decimal(str(max_lat)),
            longitude__gte=Decimal(str(min_lon)),
            longitude__lte=Decimal(str(max_lon)),
        )
        results = []
        for facility in facilities:
            distance = haversine_km(lat, lng, float(facility.latitude), float(facility.longitude))
            if distance <= radius:
                item = PublicFacilitySerializer(facility).data
                item["distance_km"] = distance
                results.append(item)
        results.sort(key=lambda f: f["distance_km"])
        return Response(results[:50])


class DonorDirectoryView(APIView):
    permission_classes = [IsDonorDirectoryViewer]

    def get(self, request):
        qs = DonorProfile.objects.select_related("user").filter(
            user__is_active=True, user__is_suspended=False, deactivated_at__isnull=True
        )
        blood_group = request.query_params.get("blood_group", "")
        if blood_group:
            qs = qs.filter(blood_group=blood_group)
        city = request.query_params.get("city", "")
        if city:
            qs = qs.filter(city__icontains=city)
        if request.query_params.get("available") == "true":
            qs = qs.filter(is_available=True, matching_consent=True)
        search = request.query_params.get("search", "")
        if search:
            qs = qs.filter(Q(display_name__icontains=search) | Q(city__icontains=search))
        qs = qs.order_by("-updated_at")
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(PublicDonorSerializer(page, many=True).data)


class DonorDetailView(APIView):
    permission_classes = [IsDonorDirectoryViewer]

    def get(self, request, donor_id):
        profile = DonorProfile.objects.select_related("user").filter(id=donor_id).first()
        if not profile:
            raise NotFoundError("Donor not found.")
        return Response(PublicDonorSerializer(profile).data)
