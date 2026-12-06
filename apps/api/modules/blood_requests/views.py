"""Blood request API."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from common.audit import log_audit
from common.exceptions import DomainError, NotFoundError
from common.idempotency import cached_idempotent_response, store_idempotent_response
from common.permissions import IsEmailVerified, user_has_role
from modules.accounts.models import User
from modules.blood_requests.models import BloodRequest, DonorResponse, RequestEvent
from modules.blood_requests.serializers import (
    AssignCoordinatorSerializer,
    BloodRequestCreateSerializer,
    BloodRequestListSerializer,
    BloodRequestSerializer,
    CancelSerializer,
    DonorResponseSerializer,
    FulfillSerializer,
    RejectionSerializer,
    RequestEventSerializer,
    RequestUpdateSerializer,
    RespondSerializer,
)
from modules.blood_requests.services import (
    cancel_request,
    can_view_request,
    create_request,
    record_fulfillment,
    reject_request,
    respond_invitation,
    submit_request,
    verify_request,
    visible_requests_for,
)
from modules.donors.models import DonorProfile
from modules.facilities.services import staff_membership


def get_request_or_404(request_id) -> BloodRequest:
    request_obj = BloodRequest.objects.select_related("facility", "requester").filter(id=request_id).first()
    if not request_obj:
        raise NotFoundError("Blood request not found.")
    return request_obj


def detail_context(user, request_obj=None):
    return {
        "viewer_id": user.id,
        "membership": staff_membership(user, request_obj.facility) if request_obj else None,
        "include_responses": bool(
            request_obj
            and (
                user_has_role(user, "super_admin", "regional_admin")
                or staff_membership(user, request_obj.facility)
                or request_obj.requester_id == user.id
            )
        ),
    }


class BloodRequestListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = visible_requests_for(request.user)
        status_filter = request.query_params.get("status", "").strip()
        if status_filter == "open":
            qs = qs.exclude(status__in=["fulfilled", "cancelled", "expired", "rejected"])
        elif status_filter:
            qs = qs.filter(status=status_filter)
        urgency = request.query_params.get("urgency", "")
        if urgency:
            qs = qs.filter(urgency=urgency)
        component = request.query_params.get("component", "")
        if component:
            qs = qs.filter(component=component)
        facility = request.query_params.get("facility", "")
        if facility:
            qs = qs.filter(facility_id=facility)
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(request_code__icontains=search) | Q(facility__name__icontains=search))
        qs = qs.order_by("-created_at")
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(BloodRequestListSerializer(page, many=True).data)

    def post(self, request):
        if not request.user.is_email_verified:
            raise DomainError("Verify your email before creating a blood request.", code="email_unverified", status_code=403)
        endpoint = "requests.create"
        cached = cached_idempotent_response(request, endpoint)
        if cached is not None:
            return cached
        serializer = BloodRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from modules.facilities.models import Facility

        data = serializer.validated_data
        data["facility"] = Facility.objects.get(id=serializer.validated_data["facility"])
        request_obj = create_request(actor=request.user, data=data, request=request)
        response = Response(
            BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data,
            status=status.HTTP_201_CREATED,
        )
        store_idempotent_response(request, endpoint, response)
        return response


class EmergencySOSView(APIView):
    permission_classes = [IsAuthenticated, IsEmailVerified]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "sos"

    def post(self, request):
        since = timezone.now() - timedelta(hours=24)
        recent = BloodRequest.objects.filter(requester=request.user, is_emergency=True, created_at__gte=since).count()
        if recent >= settings.SOS_MAX_PER_24H:
            raise DomainError(
                "Emergency limit reached. Contact the hospital or emergency services directly.",
                code="sos_limit_reached",
                status_code=429,
            )
        serializer = BloodRequestCreateSerializer(data={**request.data, "is_emergency": True, "urgency": "critical"})
        serializer.is_valid(raise_exception=True)
        from modules.facilities.models import Facility

        data = serializer.validated_data
        data["facility"] = Facility.objects.get(id=serializer.validated_data["facility"])
        request_obj = create_request(actor=request.user, data=data, request=request, emergency=True)
        try:
            from modules.security.services import evaluate_sos_frequency

            evaluate_sos_frequency(request.user, request_obj)
        except Exception:
            pass
        log_audit(
            actor=request.user,
            action="request.sos_created",
            entity_type="blood_request",
            entity_id=request_obj.id,
            request=request,
        )
        return Response(
            {
                "request": BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data,
                "message": (
                    "Emergency request submitted for hospital verification. LifeLink AI does not replace "
                    "emergency medical services — call local emergency services if someone is in immediate danger."
                ),
            },
            status=status.HTTP_201_CREATED,
        )


class BloodRequestDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        if not can_view_request(request.user, request_obj):
            raise DomainError("You cannot view this request.", code="access_denied", status_code=403)
        context = detail_context(request.user, request_obj)
        return Response(BloodRequestSerializer(request_obj, context=context).data)

    def patch(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        if request_obj.requester_id != request.user.id:
            raise DomainError("Only the requester can edit this request.", code="access_denied", status_code=403)
        if request_obj.status != BloodRequest.Status.DRAFT:
            raise DomainError("Only draft requests can be edited.", code="not_draft", status_code=409)
        serializer = RequestUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        for key, value in serializer.validated_data.items():
            setattr(request_obj, key, value)
        request_obj.save()
        return Response(BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data)


class SubmitRequestView(APIView):
    permission_classes = [IsAuthenticated, IsEmailVerified]

    def post(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        if request_obj.requester_id != request.user.id:
            raise DomainError("Only the requester can submit.", code="access_denied", status_code=403)
        request_obj = submit_request(request_obj, actor=request.user, request=request)
        return Response(BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data)


class VerifyRequestView(APIView):
    permission_classes = [IsAuthenticated, IsEmailVerified]

    def post(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        note = request.data.get("note", "")
        request_obj = verify_request(request_obj, actor=request.user, note=note, request=request)
        return Response(BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data)


class RejectRequestView(APIView):
    permission_classes = [IsAuthenticated, IsEmailVerified]

    def post(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        serializer = RejectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_obj = reject_request(request_obj, actor=request.user, reason=serializer.validated_data["reason"], request=request)
        return Response(BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data)


class CancelRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_obj = cancel_request(request_obj, actor=request.user, reason=serializer.validated_data.get("reason", ""), request=request)
        return Response(BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data)


class FulfillRequestView(APIView):
    permission_classes = [IsAuthenticated, IsEmailVerified]

    def post(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        serializer = FulfillSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_obj = record_fulfillment(
            request_obj,
            actor=request.user,
            units=serializer.validated_data["units"],
            note=serializer.validated_data.get("note", ""),
            request=request,
        )
        return Response(BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data)


class RequestTimelineView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        if not can_view_request(request.user, request_obj):
            raise DomainError("You cannot view this request.", code="access_denied", status_code=403)
        events = request_obj.events.select_related("actor")
        return Response(RequestEventSerializer(events, many=True).data)


class InvitationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = DonorProfile.objects.filter(user=request.user).first()
        if not profile:
            return Response([])
        responses = (
            DonorResponse.objects.select_related("request__facility", "match")
            .filter(donor=profile)
            .order_by("-created_at")
        )
        if request.query_params.get("pending") == "true":
            responses = responses.filter(status=DonorResponse.Status.INVITED)
        return Response(DonorResponseSerializer(responses[:100], many=True).data)


class RespondInvitationView(APIView):
    permission_classes = [IsAuthenticated, IsEmailVerified]

    def post(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        serializer = RespondSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        response = respond_invitation(
            request_obj,
            actor=request.user,
            decision=serializer.validated_data["decision"],
            note=serializer.validated_data.get("note", ""),
            request=request,
        )
        return Response(DonorResponseSerializer(response).data)


class RequestResponsesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        if not (
            user_has_role(request.user, "super_admin", "regional_admin")
            or staff_membership(request.user, request_obj.facility)
            or request_obj.requester_id == request.user.id
        ):
            raise DomainError("You cannot view donor responses.", code="access_denied", status_code=403)
        responses = request_obj.donor_responses.select_related("donor__user", "match")
        return Response(DonorResponseSerializer(responses, many=True).data)


class AssignCoordinatorView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id):
        request_obj = get_request_or_404(request_id)
        if not staff_membership(request.user, request_obj.facility) and not user_has_role(request.user, "super_admin", "regional_admin"):
            raise DomainError("Only facility staff can assign a coordinator.", code="access_denied", status_code=403)
        serializer = AssignCoordinatorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coordinator = User.objects.filter(id=serializer.validated_data["user_id"], is_active=True).first()
        if not coordinator:
            raise NotFoundError("Coordinator not found.")
        if not coordinator.has_role("volunteer", "hospital_staff", "blood_bank_staff", "regional_admin"):
            raise DomainError("Select a volunteer or facility staff coordinator.", code="invalid_coordinator")
        request_obj.assigned_coordinator = coordinator
        request_obj.save(update_fields=["assigned_coordinator", "updated_at"])
        request_obj.events.create(
            event_type=RequestEvent.EventType.NOTE,
            actor=request.user,
            message=f"Coordinator assigned: {coordinator.get_short_name()}.",
        )
        return Response(BloodRequestSerializer(request_obj, context=detail_context(request.user, request_obj)).data)
