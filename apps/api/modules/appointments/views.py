"""Appointment API."""
from __future__ import annotations

from datetime import datetime, timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import DomainError, NotFoundError
from common.permissions import user_has_role
from modules.appointments.models import Appointment
from modules.appointments.serializers import (
    AppointmentCreateSerializer,
    AppointmentSerializer,
    CancelSerializer,
    CompleteSerializer,
    RescheduleSerializer,
)
from modules.appointments.services import (
    appointments_for,
    available_slots,
    book_appointment,
    cancel_appointment,
    complete_appointment,
    reschedule_appointment,
)
from modules.blood_requests.models import BloodRequest
from modules.donors.models import DonorProfile
from modules.donors.serializers import DonationRecordSerializer
from modules.facilities.models import Facility
from modules.facilities.services import staff_membership


class SlotsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = Facility.objects.filter(id=request.query_params.get("facility")).first()
        if not facility or not facility.is_verified:
            raise NotFoundError("Verified facility not found.")
        raw_day = request.query_params.get("date", "")
        try:
            day = datetime.strptime(raw_day, "%Y-%m-%d").date()
        except ValueError:
            day = timezone.localdate()
        if day < timezone.localdate() or day > timezone.localdate() + timedelta(days=90):
            raise DomainError("Choose a date within the next 90 days.", code="invalid_date")
        return Response({"date": day.isoformat(), "facility_id": str(facility.id), "slots": available_slots(facility, day)})


class AppointmentListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = appointments_for(request.user)
        status_filter = request.query_params.get("status", "")
        if status_filter:
            qs = qs.filter(status=status_filter)
        if request.query_params.get("upcoming") == "true":
            qs = qs.filter(scheduled_at__gte=timezone.now()).order_by("scheduled_at")
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(AppointmentSerializer(page, many=True).data)

    def post(self, request):
        serializer = AppointmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        facility = Facility.objects.filter(id=data["facility"]).first()
        if not facility:
            raise NotFoundError("Facility not found.")
        donor = None
        if data.get("donor_id"):
            if not staff_membership(request.user, facility) and not user_has_role(request.user, "super_admin", "regional_admin"):
                raise DomainError("Staff access required to book for another donor.", code="access_denied", status_code=403)
            donor = DonorProfile.objects.filter(id=data["donor_id"]).first()
        else:
            donor = DonorProfile.objects.filter(user=request.user).first()
        if not donor:
            raise NotFoundError("Create a donor profile first.", code="donor_profile_missing")
        request_obj = None
        if data.get("request_id"):
            request_obj = BloodRequest.objects.filter(id=data["request_id"]).first()
            if not request_obj:
                raise NotFoundError("Blood request not found.")
        appointment = book_appointment(
            actor=request.user,
            donor=donor,
            facility=facility,
            scheduled_at=data["scheduled_at"],
            request_obj=request_obj,
            notes=data.get("notes", ""),
            request=request,
        )
        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)


def get_appointment(user, appointment_id) -> Appointment:
    appointment = Appointment.objects.select_related("donor__user", "facility", "request").filter(id=appointment_id).first()
    if not appointment:
        raise NotFoundError("Appointment not found.")
    is_owner = appointment.donor.user_id == user.id
    is_staff = bool(staff_membership(user, appointment.facility))
    if not (is_owner or is_staff or user_has_role(user, "super_admin", "regional_admin")):
        raise DomainError("You cannot access this appointment.", code="access_denied", status_code=403)
    return appointment


class AppointmentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, appointment_id):
        appointment = get_appointment(request.user, appointment_id)
        return Response(AppointmentSerializer(appointment).data)


class CancelAppointmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, appointment_id):
        appointment = get_appointment(request.user, appointment_id)
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = cancel_appointment(
            appointment, actor=request.user, reason=serializer.validated_data.get("reason", ""), request=request
        )
        return Response(AppointmentSerializer(appointment).data)


class RescheduleAppointmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, appointment_id):
        appointment = get_appointment(request.user, appointment_id)
        serializer = RescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = reschedule_appointment(
            appointment, actor=request.user, scheduled_at=serializer.validated_data["scheduled_at"], request=request
        )
        return Response(AppointmentSerializer(appointment).data)


class CheckInAppointmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, appointment_id):
        appointment = get_appointment(request.user, appointment_id)
        if not staff_membership(request.user, appointment.facility) and not user_has_role(
            request.user, "super_admin", "regional_admin"
        ):
            raise DomainError("Facility staff access required.", code="access_denied", status_code=403)
        if appointment.status not in {Appointment.Status.SCHEDULED, Appointment.Status.CONFIRMED}:
            raise DomainError("Appointment cannot be checked in.", code="invalid_status", status_code=409)
        appointment.status = Appointment.Status.CHECKED_IN
        appointment.save(update_fields=["status", "updated_at"])
        return Response(AppointmentSerializer(appointment).data)


class CompleteAppointmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, appointment_id):
        appointment = get_appointment(request.user, appointment_id)
        serializer = CompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = complete_appointment(
            appointment,
            actor=request.user,
            outcome=serializer.validated_data["outcome"],
            component=serializer.validated_data.get("component", "whole_blood"),
            notes=serializer.validated_data.get("notes", ""),
            request=request,
        )
        payload = {"appointment": AppointmentSerializer(result["appointment"]).data}
        if result["donation"]:
            payload["donation"] = DonationRecordSerializer(result["donation"]).data
        return Response(payload)
