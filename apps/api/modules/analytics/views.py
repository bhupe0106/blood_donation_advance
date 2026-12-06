"""Role-aware live analytics. No fabricated production statistics."""
from __future__ import annotations

from datetime import timedelta

from django.db import connection
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import DomainError
from common.permissions import IsAdminOrRegionalAdmin, user_has_role
from modules.accounts.models import User
from modules.analytics.forecasting import latest_snapshot, train_and_store
from modules.appointments.models import Appointment
from modules.blood_requests.models import BloodRequest, DonorResponse
from modules.donation_camps.models import DonationCamp
from modules.donors.models import DonationRecord, DonorProfile
from modules.facilities.models import Facility
from modules.facilities.services import require_facility_staff, user_facilities
from modules.inventory.models import BloodUnit, InventoryMovement, StockReservation
from modules.inventory.services import facility_summary
from modules.notifications.models import NotificationDelivery
from modules.security.models import AuditLog, RiskSignal


def _facility(request):
    facilities = list(user_facilities(request.user)[:2])
    if len(facilities) == 1:
        return facilities[0]
    facility_id = request.query_params.get("facility")
    if facility_id:
        facility = Facility.objects.filter(id=facility_id).first()
        if not facility:
            raise DomainError("Facility not found.", code="not_found", status_code=404)
        require_facility_staff(request.user, facility)
        return facility
    if not facilities:
        raise DomainError("You are not associated with a facility.", code="no_facility", status_code=403)
    raise DomainError("Specify a facility.", code="facility_required")


def _open_requests():
    return BloodRequest.objects.exclude(status__in=["fulfilled", "cancelled", "expired", "rejected"])


class DonorAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = DonorProfile.objects.filter(user=request.user).first()
        if not profile:
            return Response({"has_profile": False, "data_source": "live", "generated_at": timezone.now()})
        donations = DonationRecord.objects.filter(profile=profile).select_related("facility")
        appointments = Appointment.objects.filter(donor=profile)
        invitations = DonorResponse.objects.filter(donor=profile)
        return Response(
            {
                "has_profile": True,
                "total_donations": donations.count(),
                "units_donated": donations.aggregate(total=Count("id"))["total"],
                "last_donation": profile.last_donation_date,
                "upcoming_appointments": appointments.filter(
                    status__in=["scheduled", "confirmed"], scheduled_at__gte=timezone.now()
                ).count(),
                "pending_invitations": invitations.filter(status="invited").count(),
                "accepted_invitations": invitations.filter(status__in=["accepted", "completed"]).count(),
                "nearby_camps": DonationCamp.objects.filter(
                    status="published", starts_at__gte=timezone.now(), city__iexact=profile.city or "none"
                ).count(),
                "donation_trend": list(
                    donations.values("donated_at").annotate(count=Count("id")).order_by("donated_at")[:24]
                ),
                "data_source": "live",
                "generated_at": timezone.now(),
            }
        )


class RequesterAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        requests = BloodRequest.objects.filter(requester=request.user)
        total = requests.count()
        fulfilled = requests.filter(status="fulfilled").count()
        active = _open_requests().filter(requester=request.user).count()
        responses = DonorResponse.objects.filter(request__requester=request.user)
        return Response(
            {
                "total_requests": total,
                "active_requests": active,
                "fulfilled_requests": fulfilled,
                "cancelled_requests": requests.filter(status="cancelled").count(),
                "fulfilment_rate": round(100 * fulfilled / total, 1) if total else 0,
                "donors_invited": responses.count(),
                "donors_accepted": responses.filter(status__in=["accepted", "completed"]).count(),
                "status_breakdown": list(requests.values("status").annotate(count=Count("id")).order_by("status")),
                "data_source": "live",
                "generated_at": timezone.now(),
            }
        )


class HospitalAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = _facility(request)
        requests = BloodRequest.objects.filter(facility=facility)
        verified = requests.filter(verification_status="verified")
        fulfilled = requests.filter(status="fulfilled")
        total = requests.count()
        today = timezone.localdate()
        appointments = Appointment.objects.filter(facility=facility)
        avg_fulfilment = (
            fulfilled.annotate(
                duration=ExpressionWrapper(F("updated_at") - F("created_at"), output_field=DurationField())
            ).aggregate(avg=Avg("duration"))["avg"]
        )
        inventory = facility_summary(facility)
        try:
            membership = require_facility_staff(request.user, facility)
            my_role = membership.staff_role
        except Exception:
            my_role = None
        return Response(
            {
                "facility": {"id": str(facility.id), "name": facility.name, "city": facility.city, "my_role": my_role},
                "total_requests": total,
                "verified_requests": verified.count(),
                "pending_verification": requests.filter(verification_status="pending").count(),
                "active_verified_requests": verified.exclude(status__in=["fulfilled", "cancelled", "expired", "rejected"]).count(),
                "fulfilled_requests": fulfilled.count(),
                "fulfilment_rate": round(100 * fulfilled.count() / total, 1) if total else 0,
                "average_fulfilment_hours": round(avg_fulfilment.total_seconds() / 3600, 1) if avg_fulfilment else None,
                "appointments_today": appointments.filter(scheduled_at__date=today).exclude(status="cancelled").count(),
                "appointments_upcoming": appointments.filter(
                    scheduled_at__gte=timezone.now(), status__in=["scheduled", "confirmed"]
                ).count(),
                "units_recorded": DonationRecord.objects.filter(facility=facility).count(),
                "inventory_available_units": inventory["available_units"],
                "inventory_expiring_soon": inventory["expiring_in_7_days"],
                "demand_trend": list(
                    requests.filter(created_at__gte=timezone.now() - timedelta(days=30))
                    .annotate(day=TruncDate("created_at"))
                    .values("day")
                    .annotate(count=Count("id"))
                    .order_by("day")
                ),
                "status_breakdown": list(requests.values("status").annotate(count=Count("id")).order_by("status")),
                "data_source": "live",
                "generated_at": timezone.now(),
            }
        )


class BloodBankAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        facility = _facility(request)
        if facility.facility_type != Facility.Type.BLOOD_BANK:
            if not user_has_role(request.user, "super_admin", "regional_admin"):
                raise DomainError("Select a blood bank facility.", code="invalid_facility")
        summary = facility_summary(facility)
        today = timezone.localdate()
        movements = InventoryMovement.objects.filter(facility=facility)
        return Response(
            {
                **summary,
                "active_reservations": StockReservation.objects.filter(
                    unit__facility=facility, status="active"
                ).count(),
                "movement_trend": list(
                    movements.filter(created_at__gte=timezone.now() - timedelta(days=14))
                    .annotate(day=TruncDate("created_at"))
                    .values("day")
                    .annotate(count=Count("id"))
                    .order_by("day")
                ),
                "expiring_units": list(
                    BloodUnit.objects.filter(
                        facility=facility,
                        storage_status="in_storage",
                        expiry_date__gte=today,
                        expiry_date__lte=today + timedelta(days=7),
                    )
                    .values("unit_code", "blood_group", "component", "expiry_date")[:20]
                ),
                "data_source": "live",
                "generated_at": timezone.now(),
            }
        )


class VolunteerAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        assigned = _open_requests().filter(assigned_coordinator=request.user)
        return Response(
            {
                "assigned_requests": assigned.count(),
                "critical_assigned": assigned.filter(urgency="critical").count(),
                "upcoming_camps": DonationCamp.objects.filter(status="published", starts_at__gte=timezone.now()).count(),
                "requests": list(assigned.values("id", "request_code", "urgency", "status", "facility__name")[:20]),
                "data_source": "live",
                "generated_at": timezone.now(),
            }
        )


class AdminAnalyticsView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def get(self, request):
        total_requests = BloodRequest.objects.count()
        fulfilled = BloodRequest.objects.filter(status="fulfilled").count()
        last_30 = timezone.now() - timedelta(days=30)
        deliveries = NotificationDelivery.objects.filter(created_at__gte=last_30)
        delivery_total = deliveries.count()
        sent = deliveries.filter(status="sent").count()
        return Response(
            {
                "users": {
                    "total": User.objects.count(),
                    "active": User.objects.filter(is_active=True, is_suspended=False).count(),
                    "suspended": User.objects.filter(is_suspended=True).count(),
                    "verified_email": User.objects.filter(is_email_verified=True).count(),
                },
                "donors": {
                    "profiles": DonorProfile.objects.count(),
                    "available_consenting": DonorProfile.objects.filter(
                        is_available=True, matching_consent=True, user__is_active=True
                    ).count(),
                    "verified": DonorProfile.objects.filter(verification_status="verified").count(),
                },
                "facilities": {
                    "total": Facility.objects.count(),
                    "verified": Facility.objects.filter(verification_status="verified", is_active=True).count(),
                    "pending": Facility.objects.filter(verification_status="pending").count(),
                },
                "requests": {
                    "total": total_requests,
                    "active": _open_requests().count(),
                    "verified": BloodRequest.objects.filter(verification_status="verified").count(),
                    "fulfilled": fulfilled,
                    "fulfilment_rate": round(100 * fulfilled / total_requests, 1) if total_requests else 0,
                },
                "regional_demand": list(
                    BloodRequest.objects.filter(created_at__gte=last_30)
                    .values("facility__city")
                    .annotate(count=Count("id"))
                    .order_by("-count")[:10]
                ),
                "trust": {
                    "open_risk_signals": RiskSignal.objects.filter(status="open").count(),
                    "audit_events_30d": AuditLog.objects.filter(created_at__gte=last_30).count(),
                },
                "notifications": {
                    "deliveries_30d": delivery_total,
                    "sent": sent,
                    "success_rate": round(100 * sent / delivery_total, 1) if delivery_total else None,
                },
                "platform": {
                    "database": connection.vendor,
                    "timezone": str(timezone.get_current_timezone()),
                },
                "data_source": "live",
                "generated_at": timezone.now(),
            }
        )


class PublicStatsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(
            {
                "verified_facilities": Facility.objects.filter(verification_status="verified", is_active=True).count(),
                "consenting_donors": DonorProfile.objects.filter(matching_consent=True, user__is_active=True).count(),
                "verified_requests": BloodRequest.objects.filter(verification_status="verified").count(),
                "fulfilled_requests": BloodRequest.objects.filter(status="fulfilled").count(),
                "upcoming_camps": DonationCamp.objects.filter(status="published", starts_at__gte=timezone.now()).count(),
                "data_source": "live",
                "note": "Counts are read from this deployment's database. Seeded demo records are labelled in the demo banner.",
                "generated_at": timezone.now(),
            }
        )


class ForecastView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not user_has_role(request.user, "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin"):
            raise DomainError("Forecasting is available to facility and platform staff.", code="access_denied", status_code=403)
        snapshot = latest_snapshot(
            region=request.query_params.get("region"),
            component=request.query_params.get("component"),
        )
        if not snapshot:
            return Response(
                {
                    "available": False,
                    "message": "No forecast has been generated. A super administrator can run the synthetic baseline trainer.",
                }
            )
        return Response(
            {
                "available": True,
                "id": str(snapshot.id),
                "region": snapshot.region,
                "component": snapshot.component,
                "horizon_days": snapshot.horizon_days,
                "model_version": snapshot.model_version,
                "trained_until": snapshot.trained_until,
                "generated_at": snapshot.generated_at,
                "metrics": snapshot.metrics,
                "series": snapshot.series,
                "summary": snapshot.summary,
                "is_synthetic": snapshot.is_synthetic,
                "notes": snapshot.notes,
                "disclaimer": (
                    "Synthetic demonstration forecast. Not a real hospital prediction and not connected to live inventory. "
                    "Do not use for clinical supply decisions."
                ),
            }
        )


class ForecastTrainView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def post(self, request):
        region = str(request.data.get("region", "Chennai"))[:100]
        component = request.data.get("component", "rbc")
        if component not in {"rbc", "plasma", "platelets", "whole_blood"}:
            raise DomainError("Invalid component.", code="invalid_component")
        snapshot = train_and_store(region=region, component=component, horizon_days=14)
        return Response(
            {
                "id": str(snapshot.id),
                "is_synthetic": True,
                "metrics": snapshot.metrics,
                "summary": snapshot.summary,
                "note": "Synthetic baseline trained and stored. Label remains synthetic in all views.",
            },
            status=201,
        )
