from rest_framework import serializers

from modules.notifications.models import Notification, NotificationDelivery, NotificationPreference, PushSubscription


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "notification_type", "title", "body", "data", "priority", "is_read", "created_at"]


class DeliverySerializer(serializers.ModelSerializer):
    channel_display = serializers.CharField(source="get_channel_display", read_only=True)

    class Meta:
        model = NotificationDelivery
        fields = ["id", "channel", "channel_display", "status", "attempts", "provider", "last_error", "sent_at", "created_at"]


class PreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ["id", "notification_type", "channel", "enabled", "quiet_hours_start", "quiet_hours_end"]


class PreferenceUpdateSerializer(serializers.Serializer):
    notification_type = serializers.CharField(max_length=60)
    channel = serializers.ChoiceField(choices=NotificationDelivery.Channel.values)
    enabled = serializers.BooleanField()
    quiet_hours_start = serializers.TimeField(required=False, allow_null=True)
    quiet_hours_end = serializers.TimeField(required=False, allow_null=True)


class PushSubscribeSerializer(serializers.Serializer):
    endpoint = serializers.URLField(max_length=500)
    keys = serializers.DictField()

    def validate_keys(self, value):
        if not value.get("p256dh") or not value.get("auth"):
            raise serializers.ValidationError("Missing push subscription keys.")
        return value


class PushSubscriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushSubscription
        fields = ["id", "endpoint", "is_active", "created_at"]
