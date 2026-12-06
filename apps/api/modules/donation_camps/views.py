"""Camp API views."""
from __future__ import annotations

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.audit import log_audit
from common.exceptions import DomainError, NotFoundError
from common.permissions import IsAdminOrRegionalAdmin, user_has_role
from modules.donation_camps.models import CampRegistration, DonationCamp
from modules.donors.models import DonorProfile
from modules.facilities.models import Facility
from modules.facilities.services import require_facility_staff, staff_membership


class CampSerializer(serializers.ModelSerializer):
    organizer_name = serializers.CharField(source="organizer.name", read_only=True)
    registered_count = serializers.IntegerField(read_only=True)
    remaining_capacity = serializers.SerializerMethodField()
    my_registration = serializers.SerializerMethodField()

    class Meta:
        model = DonationCamp
        fields = [
            "id",
            "organizer",
            "organizer_name",
            "name",
            "description",
            "address_line",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "starts_at",
            "ends_at",
            "capacity",
            "status",
            "registered_count",
            "remaining_capacity",
            "my_registration",
            "created_at",
        ]

    def get_remaining_capacity(self, obj) -> int:
        return max(0, obj.capacity - obj.registered_count)

    def get_my_registration(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        registration = (
            CampRegistration.objects.filter(camp=obj, donor__user=request.user)
            .values("id", "status", "certificate_code")
            .first()
        )
        return registration


class CampCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = DonationCamp
        fields = [
            "name",
            "description",
            "address_line",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "starts_at",
            "ends_at",
            "capacity",
        ]

    def validate(self, attrs):
        if attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError({"ends_at": "Camp must end after it starts."})
        if attrs["starts_at"] <= timezone.now():
            raise serializers.ValidationError({"starts_at": "Camp must start in the future."})
        if attrs["capacity"] < 5:
            raise serializers.ValidationError({"capacity": "Capacity must be at least 5."})
        return attrs


class CampDetailSerializer(CampSerializer):
    rejection_reason = serializers.CharField(read_only=True)


class RegistrationSerializer(serializers.ModelSerializer):
    donor_name = serializers.SerializerMethodField()
    donor_blood_group = serializers.CharField(source="donor.blood_group", read_only=True)

    class Meta:
        model = CampRegistration
        fields = ["id", "camp", "donor_name", "donor_blood_group", "status", "certificate_code", "created_at"]

    def get_donor_name(self, obj) -> str:
        name = obj.donor.display_name or obj.donor.user.full_name
        parts = name.split()
        return name if len(parts) <= 1 else f"{parts[0]} {parts[-1][0]}."


class CampListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        qs = DonationCamp.objects.select_related("organizer").filter(
            status=DonationCamp.Status.PUBLISHED, starts_at__gte=timezone.now()
        )
        city = request.query_params.get("city", "")
        if city:
            qs = qs.filter(city__icontains=city)
        search = request.query_params.get("search", "")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(organizer__name__icontains=search))
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs.order_by("starts_at"), request)
        return paginator.get_paginated_response(CampSerializer(page, many=True, context={"request": request}).data)


class CampDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, camp_id):
        camp = DonationCamp.objects.select_related("organizer").filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        if camp.status != DonationCamp.Status.PUBLISHED:
            if not request.user.is_authenticated or not (
                user_has_role(request.user, "super_admin", "regional_admin") or staff_membership(request.user, camp.organizer)
            ):
                raise NotFoundError("Camp not found.")
        return Response(CampDetailSerializer(camp, context={"request": request}).data)


class CampCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CampCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        facility = Facility.objects.filter(id=request.data.get("organizer")).first()
        if not facility:
            raise NotFoundError("Organizer facility not found.")
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, facility, manager_only=True)
        if not facility.is_verified:
            raise DomainError("Only verified organisations can host camps.", code="facility_unverified")
        camp = DonationCamp.objects.create(
            organizer=facility, created_by=request.user, **serializer.validated_data
        )
        log_audit(actor=request.user, action="camp.created", entity_type="donation_camp", entity_id=camp.id, request=request)
        return Response(CampSerializer(camp, context={"request": request}).data, status=status.HTTP_201_CREATED)


class CampSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, camp.organizer, manager_only=True)
        if camp.status != DonationCamp.Status.DRAFT:
            raise DomainError("Only drafts can be submitted for verification.", code="invalid_status", status_code=409)
        camp.status = DonationCamp.Status.PENDING
        camp.save(update_fields=["status", "updated_at"])
        return Response(CampSerializer(camp, context={"request": request}).data)


class CampVerifyView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def post(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        approved = request.data.get("approved")
        if not isinstance(approved, bool):
            raise DomainError("approved must be true or false.", code="invalid_action")
        if camp.status != DonationCamp.Status.PENDING:
            raise DomainError("Camp is not awaiting verification.", code="invalid_status", status_code=409)
        camp.status = DonationCamp.Status.PUBLISHED if approved else DonationCamp.Status.REJECTED
        camp.verified_by = request.user
        camp.verified_at = timezone.now() if approved else None
        camp.rejection_reason = "" if approved else request.data.get("reason", "")[:300]
        camp.save()
        log_audit(
            actor=request.user,
            action="camp.verification_updated",
            entity_type="donation_camp",
            entity_id=camp.id,
            metadata={"approved": approved},
            request=request,
        )
        return Response(CampSerializer(camp, context={"request": request}).data)


class CampRegisterView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp or camp.status != DonationCamp.Status.PUBLISHED:
            raise NotFoundError("Published camp not found.")
        if camp.starts_at <= timezone.now():
            raise DomainError("Registration is closed for this camp.", code="registration_closed")
        donor = DonorProfile.objects.filter(user=request.user).first()
        if not donor:
            raise DomainError("Create a donor profile before registering.", code="donor_profile_missing", status_code=403)
        with transaction.atomic():
            camp = DonationCamp.objects.select_for_update().get(pk=camp.pk)
            if camp.registered_count >= camp.capacity:
                raise DomainError("This camp is full.", code="camp_full", status_code=409)
            registration, created = CampRegistration.objects.get_or_create(camp=camp, donor=donor)
            if not created and registration.status == CampRegistration.Status.REGISTERED:
                return Response({"message": "You are already registered.", "registration": RegistrationSerializer(registration).data})
            if not created:
                registration.status = CampRegistration.Status.REGISTERED
                registration.save(update_fields=["status", "updated_at"])
        log_audit(actor=request.user, action="camp.registered", entity_type="donation_camp", entity_id=camp.id, request=request)
        return Response(
            {
                "message": "Registered. Bring a photo ID to the camp.",
                "registration": RegistrationSerializer(registration).data,
            },
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        registration = CampRegistration.objects.filter(camp=camp, donor__user=request.user).first()
        if not registration:
            raise NotFoundError("Registration not found.")
        if registration.status == CampRegistration.Status.ATTENDED:
            raise DomainError("Attendance is already recorded.", code="already_attended", status_code=409)
        registration.status = CampRegistration.Status.CANCELLED
        registration.save(update_fields=["status", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyCampRegistrationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        registrations = CampRegistration.objects.select_related("camp", "donor__user").filter(donor__user=request.user)
        data = [
            {
                **RegistrationSerializer(registration).data,
                "camp_name": registration.camp.name,
                "camp_starts_at": registration.camp.starts_at,
                "camp_city": registration.camp.city,
            }
            for registration in registrations
        ]
        return Response(data)


class CampRegistrationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, camp.organizer)
        registrations = CampRegistration.objects.select_related("donor__user").filter(camp=camp)
        return Response(RegistrationSerializer(registrations, many=True).data)


class CampAttendanceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        require_facility_staff(request.user, camp.organizer)
        donor_id = request.data.get("donor_id")
        attended = request.data.get("attended")
        if not isinstance(attended, bool):
            raise DomainError("attended must be true or false.", code="invalid_action")
        registration = CampRegistration.objects.filter(camp=camp, donor_id=donor_id).first()
        if not registration:
            raise NotFoundError("Registration not found.")
        registration.status = CampRegistration.Status.ATTENDED if attended else CampRegistration.Status.NO_SHOW
        certificate = registration.issue_certificate() if attended else registration.certificate_code
        registration.save(update_fields=["status", "certificate_code", "updated_at"])
        log_audit(
            actor=request.user,
            action="camp.attendance_recorded",
            entity_type="camp_registration",
            entity_id=registration.id,
            metadata={"attended": attended},
            request=request,
        )
        return Response(
            {
                "registration": RegistrationSerializer(registration).data,
                "certificate_code": certificate,
                "note": "Certificates recognise participation; they are not medical documentation.",
            }
        )


class CampAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, camp.organizer)
        counts = dict(
            CampRegistration.objects.filter(camp=camp)
            .values_list("status")
            .annotate(count=Count("id"))
        )
        registered = counts.get(CampRegistration.Status.REGISTERED, 0)
        attended = counts.get(CampRegistration.Status.ATTENDED, 0)
        denominator = registered + attended + counts.get(CampRegistration.Status.NO_SHOW, 0)
        return Response(
            {
                "camp_id": str(camp.id),
                "capacity": camp.capacity,
                "registered": registered,
                "attended": attended,
                "cancelled": counts.get(CampRegistration.Status.CANCELLED, 0),
                "no_show": counts.get(CampRegistration.Status.NO_SHOW, 0),
                "utilisation_percent": round(100 * (registered + attended) / camp.capacity, 1) if camp.capacity else 0,
                "attendance_rate_percent": round(100 * attended / denominator, 1) if denominator else None,
            }
        )


class CampCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, camp_id):
        camp = DonationCamp.objects.filter(id=camp_id).first()
        if not camp:
            raise NotFoundError("Camp not found.")
        if not user_has_role(request.user, "super_admin", "regional_admin"):
            require_facility_staff(request.user, camp.organizer, manager_only=True)
        if camp.status in {DonationCamp.Status.CANCELLED, DonationCamp.Status.COMPLETED}:
            raise DomainError("Camp is already closed.", code="invalid_status", status_code=409)
        camp.status = DonationCamp.Status.CANCELLED
        camp.save(update_fields=["status", "updated_at"])
        from modules.notifications.services import notify

        for registration in camp.registrations.select_related("donor__user").filter(status=CampRegistration.Status.REGISTERED):
            notify(
                user=registration.donor.user,
                notification_type="camp.cancelled",
                title="Donation camp cancelled",
                body=f"{camp.name} in {camp.city} has been cancelled.",
                data={"camp_id": str(camp.id)},
                dedupe_key=f"camp-cancelled:{camp.id}:{registration.donor_id}",
            )
        return Response(CampSerializer(camp, context={"request": request}).data)
