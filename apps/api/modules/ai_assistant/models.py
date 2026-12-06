"""Reviewed educational content and assistant conversations."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import UUIDModel


class KnowledgeArticle(UUIDModel):
    class Category(models.TextChoices):
        ELIGIBILITY = "eligibility", "Eligibility guidance"
        PROCESS = "process", "Donation process"
        PREPARATION = "preparation", "Preparation"
        AFTERCARE = "aftercare", "After donation"
        PLATFORM = "platform", "Using LifeLink AI"
        EMERGENCY = "emergency", "Emergency guidance"
        PRIVACY = "privacy", "Privacy & consent"

    slug = models.SlugField(max_length=120)
    language = models.CharField(max_length=5, default="en", db_index=True)
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=30, choices=Category.choices)
    content = models.TextField()
    summary = models.CharField(max_length=400, blank=True)
    source_title = models.CharField(max_length=200, blank=True)
    source_url = models.URLField(blank=True)
    reviewed = models.BooleanField(default=False)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="articles_reviewed"
    )
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["slug", "language"], name="uniq_article_slug_language")]
        ordering = ["category", "title"]


class AssistantSession(UUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assistant_sessions")
    language = models.CharField(max_length=5, default="en")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]


class AssistantMessage(UUIDModel):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    session = models.ForeignKey(AssistantSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=Role.choices)
    content = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    escalation = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
