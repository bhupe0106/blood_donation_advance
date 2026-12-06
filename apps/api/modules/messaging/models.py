"""Request-scoped protected conversations."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import UUIDModel


class Conversation(UUIDModel):
    request = models.OneToOneField(
        "blood_requests.BloodRequest", on_delete=models.CASCADE, related_name="conversation"
    )
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="conversations", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"Conversation for {self.request.request_code}"


class Message(UUIDModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="messages_sent")
    body = models.TextField(max_length=2000)
    read_by = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="read_messages", blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["conversation", "created_at"])]
