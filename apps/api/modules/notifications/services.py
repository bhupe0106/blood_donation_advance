"""Notification orchestration with provider abstraction and deduplication."""
from __future__ import annotations

import logging
from datetime import time

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from common.realtime import broadcast, user_group
from modules.notifications.models import (
    Notification,
    NotificationDelivery,
    NotificationPreference,
    PushSubscription,
)

logger = logging.getLogger(__name__)

EXTERNAL_CHANNELS = {
    NotificationDelivery.Channel.EMAIL,
    NotificationDelivery.Channel.PUSH,
    NotificationDelivery.Channel.SMS,
    NotificationDelivery.Channel.WHATSAPP,
}
DEFAULT_QUIET_START = time(22, 0)
DEFAULT_QUIET_END = time(7, 0)


def notify(
    *,
    user,
    notification_type: str,
    title: str,
    body: str,
    data: dict | None = None,
    priority: str = "normal",
    dedupe_key: str = "",
    channels: list[str] | None = None,
) -> bool:
    """Create and deliver a notification. Returns False when deduplicated."""
    if not user or not getattr(user, "is_active", False):
        return False
    if notification_type not in Notification.Type.values:
        # Allow finer-grained event names while storing a valid category.
        stored_type = (
            Notification.Type.EMERGENCY
            if "emergency" in notification_type
            else Notification.Type.REQUEST_UPDATE
        )
    else:
        stored_type = notification_type
    try:
        with transaction.atomic():
            notification = Notification.objects.create(
                user=user,
                notification_type=stored_type,
                title=title[:160],
                body=body[:600],
                data=data or {},
                priority=priority if priority in Notification.Priority.values else "normal",
                dedupe_key=dedupe_key[:180],
            )
    except IntegrityError:
        return False

    selected = channels or _channels_for(user, notification_type, priority)
    for channel in selected:
        delivery = NotificationDelivery.objects.create(notification=notification, channel=channel)
        _dispatch_delivery(delivery)

    broadcast(
        user_group(user.id),
        "notification.created",
        {
            "id": str(notification.id),
            "title": notification.title,
            "body": notification.body,
            "priority": notification.priority,
            "type": notification.notification_type,
        },
    )
    return True


def _channels_for(user, notification_type: str, priority: str) -> list[str]:
    channels = [NotificationDelivery.Channel.IN_APP]
    if priority in {"high", "critical"}:
        pass
    if settings.NOTIFICATION_EMAIL_ENABLED and user.is_email_verified:
        channels.append(NotificationDelivery.Channel.EMAIL)
    if settings.NOTIFICATION_PUSH_ENABLED and PushSubscription.objects.filter(user=user, is_active=True).exists():
        channels.append(NotificationDelivery.Channel.PUSH)
    if settings.NOTIFICATION_SMS_ENABLED and user.is_phone_verified:
        channels.append(NotificationDelivery.Channel.SMS)
    if settings.NOTIFICATION_WHATSAPP_ENABLED and user.is_phone_verified:
        channels.append(NotificationDelivery.Channel.WHATSAPP)
    return [
        channel
        for channel in channels
        if _is_allowed(user, notification_type, channel, priority)
    ]


def _is_allowed(user, notification_type: str, channel: str, priority: str) -> bool:
    if channel == NotificationDelivery.Channel.IN_APP:
        return True
    prefs = list(NotificationPreference.objects.filter(user=user))
    specific = next(
        (p for p in prefs if p.notification_type == notification_type and p.channel == channel), None
    )
    fallback = next((p for p in prefs if p.notification_type == "*" and p.channel == channel), None)
    preference = specific or fallback
    if preference and not preference.enabled:
        return False
    if priority in {"high", "critical"}:
        return True
    quiet_start = preference.quiet_hours_start if preference and preference.quiet_hours_start else DEFAULT_QUIET_START
    quiet_end = preference.quiet_hours_end if preference and preference.quiet_hours_end else DEFAULT_QUIET_END
    now = timezone.localtime().time()
    in_quiet = (quiet_start <= now or now < quiet_end) if quiet_start > quiet_end else (quiet_start <= now < quiet_end)
    return not in_quiet


def _dispatch_delivery(delivery: NotificationDelivery) -> None:
    try:
        from modules.notifications.tasks import deliver_notification

        deliver_notification.delay(str(delivery.id))
    except Exception:  # pragma: no cover - broker unavailable
        logger.exception("Could not enqueue delivery; attempting inline")
        deliver_now(delivery)


def deliver_now(delivery: NotificationDelivery) -> None:
    delivery.attempts += 1
    try:
        if delivery.channel == NotificationDelivery.Channel.IN_APP:
            delivery.status = NotificationDelivery.Status.SENT
            delivery.provider = "internal"
            delivery.sent_at = timezone.now()
        elif delivery.channel == NotificationDelivery.Channel.EMAIL:
            _send_email(delivery)
        elif delivery.channel == NotificationDelivery.Channel.PUSH:
            delivery.status = NotificationDelivery.Status.SKIPPED
            delivery.last_error = "Web push provider not configured (set VAPID keys and adapter)."
        elif delivery.channel in {NotificationDelivery.Channel.SMS, NotificationDelivery.Channel.WHATSAPP}:
            delivery.status = NotificationDelivery.Status.SKIPPED
            delivery.last_error = f"{delivery.channel} provider not configured."
        else:
            delivery.status = NotificationDelivery.Status.SKIPPED
            delivery.last_error = "Unknown channel."
    except Exception as exc:
        delivery.status = NotificationDelivery.Status.FAILED
        delivery.last_error = str(exc)[:300]
        logger.exception("Notification delivery failed for %s", delivery.id)
    delivery.save()


def _send_email(delivery: NotificationDelivery) -> None:
    notification = delivery.notification
    send_mail(
        notification.title,
        f"{notification.body}\n\n— LifeLink AI\nThis is an automated operational message. Do not reply.",
        settings.DEFAULT_FROM_EMAIL,
        [notification.user.email],
        fail_silently=False,
    )
    delivery.status = NotificationDelivery.Status.SENT
    delivery.provider = "smtp"
    delivery.sent_at = timezone.now()
