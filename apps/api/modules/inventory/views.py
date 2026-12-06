"""Inventory API scoped to staff facilities."""
from __future__ import annotations

from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import DomainError, NotFoundError
from common.idempotency import cached_idempotent_response, store_idempotent_response
from modules.blood_requests.models import BloodRequest
from modules.facilities.models import Facility
from modules.facilities.services import require_facility_staff, user_facilities
from modules.inventory.models import BloodUnit, InventoryMovement, StockReservation
from modules.inventory.serializers import (
    BloodUnitCreateSerializer,
    BloodUnitSerializer,
    BloodUnitUpdateSerializer,
    DiscardSerializer,
    InventoryMovementSerializer,
    ReserveSerializer,
    StockReservationSerializer,
)
from modules.inventory.services import (
    discard_unit,
    facility_summary,
    issue_reservation,
    register_unit,
    release_reservation,
    reserve_units,
    update_unit,
)


def resolve_facility(user, facility_param=None) -> Facility:
    if facility_param:
        facility = Facility.objects.filter(id=facility_param).first()
        if not facility:
            raise NotFoundError("Facility not found.")
        require_facility_staff(user, facility)
        return facility
    facilities = list(user_facilities(user)[:2])
    if len(facilities) == 1:
        return facilities[0]
    if not facilities:
        raise DomainError("You are not associated with a facility.", code="no_facility", status_code=403)
    raise DomainError("Specify facility explicitly; you belong to more than one.", code="facility_required")


class InventorySummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = resolve_facility(request.user, request.query_params.get("facility"))
        return Response(facility_summary(facility))


class BloodUnitListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = resolve_facility(request.user, request.query_params.get("facility"))
        qs = BloodUnit.objects.filter(facility=facility).order_by("expiry_date")
        component = request.query_params.get("component", "")
        if component:
            qs = qs.filter(component=component)
        blood_group = request.query_params.get("blood_group", "")
        if blood_group:
            qs = qs.filter(blood_group=blood_group)
        storage_status = request.query_params.get("storage_status", "")
        if storage_status:
            qs = qs.filter(storage_status=storage_status)
        if request.query_params.get("available") == "true":
            from django.utils import timezone

            qs = qs.filter(
                storage_status=BloodUnit.StorageStatus.IN_STORAGE,
                reservation_status=BloodUnit.ReservationStatus.AVAILABLE,
                testing_status=BloodUnit.TestingStatus.PASSED,
                expiry_date__gte=timezone.localdate(),
            )
        if request.query_params.get("expiring") == "true":
            from datetime import timedelta

            from django.utils import timezone

            qs = qs.filter(
                expiry_date__gte=timezone.localdate(),
                expiry_date__lte=timezone.localdate() + timedelta(days=7),
                storage_status=BloodUnit.StorageStatus.IN_STORAGE,
            )
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(unit_code__icontains=search) | Q(traceability_reference__icontains=search))
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(BloodUnitSerializer(page, many=True).data)

    def post(self, request):
        facility = resolve_facility(request.user, request.data.get("facility"))
        serializer = BloodUnitCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        unit = register_unit(actor=request.user, facility=facility, data=serializer.validated_data, request=request)
        return Response(BloodUnitSerializer(unit).data, status=status.HTTP_201_CREATED)


class BloodUnitDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, unit_id):
        unit = BloodUnit.objects.select_related("facility").filter(id=unit_id).first()
        if not unit:
            raise NotFoundError("Blood unit not found.")
        require_facility_staff(request.user, unit.facility)
        return Response(BloodUnitSerializer(unit).data)

    def patch(self, request, unit_id):
        serializer = BloodUnitUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        unit = update_unit(unit_id, actor=request.user, data=serializer.validated_data, request=request)
        return Response(BloodUnitSerializer(unit).data)


class DiscardUnitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, unit_id):
        serializer = DiscardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        unit = discard_unit(unit_id, actor=request.user, reason=serializer.validated_data["reason"], request=request)
        return Response(BloodUnitSerializer(unit).data)


class UnitMovementsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, unit_id):
        unit = BloodUnit.objects.select_related("facility").filter(id=unit_id).first()
        if not unit:
            raise NotFoundError("Blood unit not found.")
        require_facility_staff(request.user, unit.facility)
        movements = InventoryMovement.objects.filter(unit=unit).select_related("actor")
        return Response(InventoryMovementSerializer(movements, many=True).data)


class InventoryMovementListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = resolve_facility(request.user, request.query_params.get("facility"))
        qs = InventoryMovement.objects.filter(facility=facility).select_related("actor", "unit")
        movement_type = request.query_params.get("movement_type", "")
        if movement_type:
            qs = qs.filter(movement_type=movement_type)
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(InventoryMovementSerializer(page, many=True).data)


class ReserveUnitsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        endpoint = "inventory.reserve"
        cached = cached_idempotent_response(request, endpoint)
        if cached is not None:
            return cached
        serializer = ReserveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_obj = BloodRequest.objects.select_related("facility").filter(id=serializer.validated_data["request_id"]).first()
        if not request_obj:
            raise NotFoundError("Blood request not found.")
        reservations = reserve_units(
            actor=request.user,
            request_obj=request_obj,
            unit_ids=[str(u) for u in serializer.validated_data.get("unit_ids", [])] or None,
            units=serializer.validated_data["units"],
            request=request,
        )
        response = Response(
            {"reservations": StockReservationSerializer(reservations, many=True).data},
            status=status.HTTP_201_CREATED,
        )
        store_idempotent_response(request, endpoint, response)
        return response


class ReservationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = resolve_facility(request.user, request.query_params.get("facility"))
        qs = StockReservation.objects.select_related("unit", "request").filter(unit__facility=facility)
        status_filter = request.query_params.get("status", "")
        if status_filter:
            qs = qs.filter(status=status_filter)
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(StockReservationSerializer(page, many=True).data)


class ReservationActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, reservation_id, action):
        if action == "release":
            reservation = release_reservation(reservation_id, actor=request.user, request=request)
        elif action == "issue":
            reservation = issue_reservation(reservation_id, actor=request.user, request=request)
        else:
            raise NotFoundError("Unknown reservation action.")
        return Response(StockReservationSerializer(reservation).data)


class InventoryAlertsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = resolve_facility(request.user, request.query_params.get("facility"))
        summary = facility_summary(facility)
        return Response(
            {
                "low_stock_components": summary["low_stock_components"],
                "expiring_in_7_days": summary["expiring_in_7_days"],
                "expired_units": summary["expired_units"],
                "pending_testing": summary["pending_testing"],
                "reserved_units": summary["reserved_units"],
                "generated_at": summary.get("generated_at"),
                "note": "Alerts are operational prompts, not clinical release decisions.",
            }
        )
