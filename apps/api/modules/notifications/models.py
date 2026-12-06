"""In-app, email, push and optional SMS/WhatsApp notifications."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import UUIDModel


class Notification(UUIDModel):
    class Type(models.TextChoices):
        EMERGENCY = "emergency", "Emergency request"
        EMERGENCY_VERIFIED = "emergency.verified", "Emergency verified"
        EMERGENCY_INVITATION = "request.emergency_invitation", "Emergency invitation"
        INVITATION = "request.invitation", "Donor invitation"
        VERIFICATION = "request.verification_needed", "Verification needed"
        REQUEST_UPDATE = "request.updated", "Request update"
        DONOR_RESPONSE = "request.donor_response", "Donor response"
        APPOINTMENT = "appointment.confirmed", "Appointment"
        APPOINTMENT_REMINDER = "appointment.reminder", "Appointment reminder"
        APPOINTMENT_CANCELLED = "appointment.cancelled", "Appointment cancelled"
        APPOINTMENT_COMPLETED = "appointment.completed", "Appointment completed"
        CAMP = "camp.cancelled", "Camp update"
        INVENTORY_LOW = "inventory.low", "Inventory low"
        INVENTORY_EXPIRY = "inventory.expiry", "Inventory expiry"
        SECURITY = "security", "Account security"
        ADMIN = "admin", "Administrative"
        ACCOUNT = "account", "Account"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    notification_type = models.CharField(max_length=60, choices=Type.choices, db_index=True)
    title = models.CharField(max_length=160)
    body = models.CharField(max_length=600)
    data = models.JSONField(default=dict, blank=True)
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.NORMAL, db_index=True)
    is_read = models.BooleanField(default=False, db_index=True)
    dedupe_key = models.CharField(max_length=180, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "created_at"])]
        constraints = [
            models.UniqueConstraint(fields=["user", "dedupe_key"], condition=~models.Q(dedupe_key=""), name="uniq_notification_dedupe")
        ]


class NotificationDelivery(UUIDModel):
    class Channel(models.TextChoices):
        IN_APP = "in_app", "In-app"
        EMAIL = "email", "Email"
        PUSH = "push", "Web push"
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="deliveries")
    channel = models.CharField(max_length=20, choices=Channel.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    provider = models.CharField(max_length=60, default="local")
    last_error = models.CharField(max_length=300, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class NotificationPreference(UUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preferences")
    notification_type = models.CharField(max_length=60)
    channel = models.CharField(max_length=20, choices=NotificationDelivery.Channel.choices)
    enabled = models.BooleanField(default=True)
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "notification_type", "channel"], name="uniq_notification_preference")
        ]


class PushSubscription(UUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_subscriptions")
    endpoint = models.URLField(max_length=500)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    user_agent = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "endpoint"], name="uniq_push_endpoint")]
