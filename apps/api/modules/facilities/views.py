from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import DomainError, NotFoundError
from common.permissions import IsAdminOrRegionalAdmin, user_has_role
from modules.accounts.models import User
from modules.facilities.models import Facility, FacilityStaff, FacilityVerification
from modules.facilities.serializers import (
    FacilityCreateSerializer,
    FacilitySerializer,
    FacilityStaffSerializer,
    FacilityVerificationSerializer,
    PublicFacilitySerializer,
)
from modules.facilities.services import (
    add_staff,
    create_facility,
    remove_staff,
    require_facility_staff,
    review_facility,
    user_facilities,
)


def get_facility(facility_id) -> Facility:
    facility = Facility.objects.filter(id=facility_id).first()
    if not facility:
        raise NotFoundError("Facility not found.")
    return facility


class PublicFacilityListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        qs = Facility.objects.filter(
            verification_status=Facility.VerificationStatus.VERIFIED, is_active=True
        ).order_by("name")
        city = request.query_params.get("city", "").strip()
        if city:
            qs = qs.filter(city__icontains=city)
        ftype = request.query_params.get("type", "").strip()
        if ftype:
            qs = qs.filter(facility_type=ftype)
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(city__icontains=search))
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(PublicFacilitySerializer(page, many=True).data)


class PublicFacilityDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, facility_id):
        facility = get_facility(facility_id)
        if not facility.is_verified:
            raise NotFoundError("Facility not found.")
        return Response(PublicFacilitySerializer(facility).data)


class MyFacilitiesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facilities = user_facilities(request.user).prefetch_related("staff_members")
        data = []
        for facility in facilities:
            membership = FacilityStaff.objects.filter(user=request.user, facility=facility, is_active=True).first()
            item = FacilitySerializer(facility).data
            item["my_staff_role"] = membership.staff_role if membership else None
            data.append(item)
        return Response(data)


class FacilityDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, facility_id):
        facility = get_facility(facility_id)
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, facility)
        return Response(FacilitySerializer(facility).data)

    def patch(self, request, facility_id):
        facility = get_facility(facility_id)
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, facility, manager_only=True)
        serializer = FacilityCreateSerializer(facility, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(FacilitySerializer(facility).data)


class AdminFacilityCreateView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def post(self, request):
        serializer = FacilityCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        facility = create_facility(actor=request.user, data=serializer.validated_data, request=request)
        return Response(FacilitySerializer(facility).data, status=status.HTTP_201_CREATED)


class AdminFacilityListView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def get(self, request):
        qs = Facility.objects.all().order_by("-created_at")
        status_filter = request.query_params.get("status", "")
        if status_filter:
            qs = qs.filter(verification_status=status_filter)
        search = request.query_params.get("search", "")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(registration_number__icontains=search))
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(FacilitySerializer(page, many=True).data)


class FacilityVerifyView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def post(self, request, facility_id):
        facility = get_facility(facility_id)
        status_value = request.data.get("status", "")
        notes = request.data.get("notes", "")
        facility = review_facility(facility=facility, actor=request.user, status=status_value, notes=notes, request=request)
        return Response(FacilitySerializer(facility).data)


class FacilityStaffView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, facility_id):
        facility = get_facility(facility_id)
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, facility)
        staff = FacilityStaff.objects.filter(facility=facility).select_related("user").order_by("-is_active", "created_at")
        return Response(FacilityStaffSerializer(staff, many=True).data)

    def post(self, request, facility_id):
        facility = get_facility(facility_id)
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, facility, manager_only=True)
        serializer = FacilityStaffSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = None
        if serializer.validated_data.get("user_id"):
            user = User.objects.filter(id=serializer.validated_data["user_id"]).first()
        elif serializer.validated_data.get("email"):
            user = User.objects.filter(email=serializer.validated_data["email"].strip().lower()).first()
        if not user:
            raise DomainError("No registered user found for that email or ID.", code="user_not_found", status_code=404)
        membership = add_staff(
            facility=facility,
            actor=request.user,
            user=user,
            staff_role=serializer.validated_data["staff_role"],
            request=request,
        )
        return Response(FacilityStaffSerializer(membership).data, status=status.HTTP_201_CREATED)


class FacilityStaffRemoveView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, facility_id, user_id):
        facility = get_facility(facility_id)
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, facility, manager_only=True)
        user = User.objects.filter(id=user_id).first()
        if not user:
            raise NotFoundError("User not found.")
        remove_staff(facility=facility, actor=request.user, user=user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class FacilityVerificationHistoryView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def get(self, request, facility_id):
        facility = get_facility(facility_id)
        history = FacilityVerification.objects.filter(facility=facility).select_related("reviewed_by")
        return Response(FacilityVerificationSerializer(history, many=True).data)
