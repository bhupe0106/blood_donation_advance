from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import DomainError, NotFoundError
from common.permissions import user_has_role
from modules.blood_requests.models import BloodRequest
from modules.blood_requests.services import can_view_request
from modules.facilities.services import staff_membership
from modules.matching.models import MatchingRun
from modules.matching.serializers import InviteSerializer, MatchingRunSerializer
from modules.matching.services import invite_candidates, latest_run_for, run_matching


def _request_or_404(request_id) -> BloodRequest:
    request_obj = BloodRequest.objects.select_related("facility").filter(id=request_id).first()
    if not request_obj:
        raise NotFoundError("Blood request not found.")
    return request_obj


def _can_view_matching(user, request_obj) -> bool:
    return user_has_role(user, "super_admin", "regional_admin") or bool(staff_membership(user, request_obj.facility))


class RunMatchingView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id):
        request_obj = _request_or_404(request_id)
        if not _can_view_matching(request.user, request_obj):
            raise DomainError("Only facility staff can run matching.", code="facility_scope_denied", status_code=403)
        run = run_matching(
            request_obj,
            actor=request.user,
            radius_km=request.data.get("radius_km"),
            limit=request.data.get("limit", 30),
            request=request,
        )
        return Response(
            MatchingRunSerializer(run, context={"include_candidates": True}).data,
            status=status.HTTP_201_CREATED,
        )


class InviteCandidatesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, run_id):
        run = MatchingRun.objects.select_related("request__facility").filter(id=run_id).first()
        if not run:
            raise NotFoundError("Matching run not found.")
        serializer = InviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        count = invite_candidates(
            run,
            actor=request.user,
            candidate_ids=[str(c) for c in serializer.validated_data["candidate_ids"]],
            request=request,
        )
        return Response({"invited": count, "message": f"{count} donor(s) notified."})


class RequestMatchingView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, request_id):
        request_obj = _request_or_404(request_id)
        if not can_view_request(request.user, request_obj):
            raise DomainError("You cannot view this request.", code="access_denied", status_code=403)
        run = latest_run_for(request_obj)
        if not run:
            return Response({"run": None, "detail": "No matching run has been performed."})
        include = _can_view_matching(request.user, request_obj)
        return Response({"run": MatchingRunSerializer(run, context={"include_candidates": include}).data})


class RunDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, run_id):
        run = MatchingRun.objects.select_related("request__facility").filter(id=run_id).first()
        if not run:
            raise NotFoundError("Matching run not found.")
        if not can_view_request(request.user, run.request):
            raise DomainError("You cannot view this matching run.", code="access_denied", status_code=403)
        include = _can_view_matching(request.user, run.request)
        return Response(MatchingRunSerializer(run, context={"include_candidates": include}).data)
