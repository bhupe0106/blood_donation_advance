"""Protected messaging API."""
from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import NotFoundError
from common.realtime import broadcast, conversation_group
from modules.blood_requests.models import BloodRequest
from modules.blood_requests.services import notify_safely
from modules.messaging.models import Conversation, Message
from modules.messaging.serializers import ConversationSerializer, MessageCreateSerializer, MessageSerializer
from modules.messaging.services import get_or_create_conversation, require_conversation_access


class ConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        conversations = (
            Conversation.objects.select_related("request__facility")
            .filter(participants=request.user)
            .prefetch_related("messages")
            .order_by("-updated_at")
        )
        return Response(ConversationSerializer(conversations[:50], many=True, context={"request": request}).data)


class RequestConversationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id):
        request_obj = BloodRequest.objects.select_related("facility", "requester").filter(id=request_id).first()
        if not request_obj:
            raise NotFoundError("Blood request not found.")
        conversation = get_or_create_conversation(request_obj, request.user)
        return Response(ConversationSerializer(conversation, context={"request": request}).data)


class MessageListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        conversation = Conversation.objects.select_related("request__facility").filter(id=conversation_id).first()
        if not conversation:
            raise NotFoundError("Conversation not found.")
        require_conversation_access(request.user, conversation)
        messages = conversation.messages.select_related("sender").prefetch_related("read_by")
        if request.query_params.get("before"):
            messages = messages.filter(created_at__lt=request.query_params["before"])
        page = list(messages.order_by("-created_at")[:50])
        page.reverse()
        return Response(
            {
                "conversation": ConversationSerializer(conversation, context={"request": request}).data,
                "messages": MessageSerializer(page, many=True, context={"request": request}).data,
            }
        )

    def post(self, request, conversation_id):
        conversation = Conversation.objects.select_related("request__facility", "request__requester").filter(id=conversation_id).first()
        if not conversation:
            raise NotFoundError("Conversation not found.")
        require_conversation_access(request.user, conversation)
        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = Message.objects.create(
            conversation=conversation,
            sender=request.user,
            body=serializer.validated_data["body"],
        )
        message.read_by.add(request.user)
        conversation.participants.add(request.user)
        conversation.save(update_fields=["updated_at"])
        broadcast(
            conversation_group(conversation.id),
            "message.created",
            MessageSerializer(message, context={"request": request}).data,
        )
        recipients = conversation.participants.exclude(id=request.user.id)
        if conversation.request.requester_id != request.user.id:
            recipients = (recipients | conversation.request.requester.__class__.objects.filter(id=conversation.request.requester_id))
        for recipient in recipients.distinct()[:100]:
            notify_safely(
                user=recipient,
                notification_type="request.updated",
                title="New message on a blood request",
                body=f"{request.user.get_short_name()}: {message.body[:160]}",
                data={"request_id": str(conversation.request_id), "conversation_id": str(conversation.id)},
                dedupe_key="",
            )
        return Response(MessageSerializer(message, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MarkConversationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = Conversation.objects.filter(id=conversation_id).first()
        if not conversation:
            raise NotFoundError("Conversation not found.")
        require_conversation_access(request.user, conversation)
        messages = conversation.messages.exclude(sender=request.user)
        for message in messages:
            message.read_by.add(request.user)
        return Response({"message": "Conversation marked as read."})
