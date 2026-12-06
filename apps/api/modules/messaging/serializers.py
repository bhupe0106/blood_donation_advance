from rest_framework import serializers

from modules.accounts.serializers import PublicUserSerializer
from modules.messaging.models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    sender = PublicUserSerializer(read_only=True)
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "conversation", "sender", "body", "is_read", "created_at"]

    def get_is_read(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and obj.read_by.filter(id=request.user.id).exists())


class ConversationSerializer(serializers.ModelSerializer):
    request_code = serializers.CharField(source="request.request_code", read_only=True)
    facility_name = serializers.CharField(source="request.facility.name", read_only=True)
    request_status = serializers.CharField(source="request.status", read_only=True)
    unread_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "request",
            "request_code",
            "facility_name",
            "request_status",
            "unread_count",
            "last_message",
            "updated_at",
        ]

    def get_unread_count(self, obj) -> int:
        request = self.context.get("request")
        if not request:
            return 0
        return obj.messages.exclude(read_by=request.user).exclude(sender=request.user).count()

    def get_last_message(self, obj):
        message = obj.messages.select_related("sender").last()
        if not message:
            return None
        return {"id": str(message.id), "body": message.body[:160], "sender": message.sender.get_short_name(), "created_at": message.created_at}


class MessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField(min_length=1, max_length=2000, trim_whitespace=True)

    def validate_body(self, value):
        cleaned = " ".join(value.split())
        if len(cleaned) < 1:
            raise serializers.ValidationError("Message cannot be empty.")
        if "otp" in cleaned.lower() and any(ch.isdigit() for ch in cleaned):
            raise serializers.ValidationError("Never share one-time codes in messages.")
        return cleaned
