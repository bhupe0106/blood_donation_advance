"""Celery tasks for notification delivery and scheduled operational jobs."""
from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def deliver_notification(self, delivery_id: str):
    from modules.notifications.models import NotificationDelivery
    from modules.notifications.services import deliver_now

    delivery = NotificationDelivery.objects.select_related("notification__user").filter(id=delivery_id).first()
    if not delivery or delivery.status == NotificationDelivery.Status.SENT:
        return
    deliver_now(delivery)
    if delivery.status == NotificationDelivery.Status.FAILED and delivery.attempts < 4:
        raise self.retry(countdown=30 * (2 ** (delivery.attempts - 1)))


@shared_task
def expire_requests_task():
    from modules.blood_requests.services import expire_requests

    return expire_requests()


@shared_task
def expire_reservations_task():
    from modules.inventory.services import expire_reservations

    return expire_reservations()


@shared_task
def appointment_reminders_task():
    from modules.appointments.services import send_due_reminders

    return send_due_reminders()


@shared_task
def inventory_expiry_alerts_task():
    from datetime import timedelta

    from django.utils import timezone

    from modules.inventory.models import BloodUnit
    from modules.notifications.services import notify

    today = timezone.localdate()
    expiring = BloodUnit.objects.filter(
        storage_status=BloodUnit.StorageStatus.IN_STORAGE,
        expiry_date__gte=today,
        expiry_date__lte=today + timedelta(days=3),
    ).select_related("facility")
    sent = 0
    for unit in expiring:
        for membership in unit.facility.staff_members.filter(is_active=True).select_related("user"):
            sent += int(
                notify(
                    user=membership.user,
                    notification_type="inventory.expiry",
                    title="Blood unit expiring soon",
                    body=f"{unit.unit_code} ({unit.blood_group} {unit.component}) expires {unit.expiry_date.isoformat()}.",
                    data={"unit_id": str(unit.id)},
                    priority="high",
                    dedupe_key=f"expiry:{unit.id}:{membership.user_id}",
                )
            )
    return sent
