from __future__ import annotations

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.audit import log_audit
from common.exceptions import DomainError, NotFoundError
from common.permissions import IsAdminOrRegionalAdmin
from modules.accounts.models import User
from modules.support.models import SupportTicket, TicketEvent


class TicketEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = TicketEvent
        fields = ["id", "actor_name", "message", "is_internal", "created_at"]

    def get_actor_name(self, obj) -> str:
        return obj.actor.get_short_name() if obj.actor else "System"


class TicketSerializer(serializers.ModelSerializer):
    events = serializers.SerializerMethodField()
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = SupportTicket
        fields = ["id", "code", "user_email", "subject", "category", "description", "status", "priority", "created_at", "updated_at", "events"]

    def get_events(self, obj):
        request = self.context.get("request")
        events = obj.events.select_related("actor")
        if not (request and request.user.has_role("super_admin", "regional_admin")):
            events = events.filter(is_internal=False)
        return TicketEventSerializer(events, many=True).data


class TicketCreateSerializer(serializers.Serializer):
    subject = serializers.CharField(min_length=4, max_length=180)
    category = serializers.ChoiceField(choices=SupportTicket.Category.values)
    description = serializers.CharField(min_length=20, max_length=4000)
    priority = serializers.ChoiceField(choices=["low", "normal", "high"], default="normal")


class TicketUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=SupportTicket.Status.values, required=False)
    priority = serializers.ChoiceField(choices=SupportTicket.Priority.values, required=False)
    assigned_to_id = serializers.UUIDField(required=False, allow_null=True)


class CommentSerializer(serializers.Serializer):
    message = serializers.CharField(min_length=1, max_length=4000)
    is_internal = serializers.BooleanField(default=False)


class TicketListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tickets = SupportTicket.objects.filter(user=request.user)
        return Response(TicketSerializer(tickets, many=True, context={"request": request}).data)

    def post(self, request):
        serializer = TicketCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = SupportTicket.objects.create(user=request.user, **serializer.validated_data)
        TicketEvent.objects.create(
            ticket=ticket,
            actor=request.user,
            message=ticket.description,
            is_internal=False,
        )
        log_audit(actor=request.user, action="support.ticket_created", entity_type="support_ticket", entity_id=ticket.id, request=request)
        return Response(TicketSerializer(ticket, context={"request": request}).data, status=status.HTTP_201_CREATED)


class TicketDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, ticket_id):
        ticket = SupportTicket.objects.filter(id=ticket_id).first()
        if not ticket:
            raise NotFoundError("Ticket not found.")
        if ticket.user_id != request.user.id and not request.user.has_role("super_admin", "regional_admin"):
            raise DomainError("You cannot view this ticket.", code="access_denied", status_code=403)
        return Response(TicketSerializer(ticket, context={"request": request}).data)


class TicketCommentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, ticket_id):
        ticket = SupportTicket.objects.filter(id=ticket_id).first()
        if not ticket:
            raise NotFoundError("Ticket not found.")
        is_admin = request.user.has_role("super_admin", "regional_admin")
        if ticket.user_id != request.user.id and not is_admin:
            raise DomainError("You cannot comment on this ticket.", code="access_denied", status_code=403)
        serializer = CommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("is_internal") and not is_admin:
            raise DomainError("Only support staff can post internal notes.", code="access_denied", status_code=403)
        event = TicketEvent.objects.create(
            ticket=ticket,
            actor=request.user,
            message=serializer.validated_data["message"],
            is_internal=serializer.validated_data.get("is_internal", False),
        )
        if ticket.status == SupportTicket.Status.OPEN and is_admin:
            ticket.status = SupportTicket.Status.IN_PROGRESS
            ticket.save(update_fields=["status", "updated_at"])
        return Response(TicketEventSerializer(event).data, status=status.HTTP_201_CREATED)


class AdminTicketListView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def get(self, request):
        qs = SupportTicket.objects.select_related("user").order_by("-created_at")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        if request.query_params.get("category"):
            qs = qs.filter(category=request.query_params["category"])
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(TicketSerializer(page, many=True, context={"request": request}).data)


class AdminTicketUpdateView(APIView):
    permission_classes = [IsAdminOrRegionalAdmin]

    def patch(self, request, ticket_id):
        ticket = SupportTicket.objects.filter(id=ticket_id).first()
        if not ticket:
            raise NotFoundError("Ticket not found.")
        serializer = TicketUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if "status" in data:
            TicketEvent.objects.create(
                ticket=ticket,
                actor=request.user,
                message=f"Status changed to {data['status']}.",
                is_internal=True,
            )
            ticket.status = data["status"]
        if "priority" in data:
            ticket.priority = data["priority"]
        if "assigned_to_id" in data:
            assignee = User.objects.filter(id=data["assigned_to_id"]).first() if data["assigned_to_id"] else None
            ticket.assigned_to = assignee
        ticket.save()
        log_audit(
            actor=request.user,
            action="support.ticket_updated",
            entity_type="support_ticket",
            entity_id=ticket.id,
            metadata={k: str(v) for k, v in data.items()},
            request=request,
        )
        return Response(TicketSerializer(ticket, context={"request": request}).data)
