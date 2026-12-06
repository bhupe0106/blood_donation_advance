"""Realtime broadcast helpers (safe no-op if channel layer is unavailable)."""
from __future__ import annotations

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


def broadcast(group: str, event_type: str, payload: dict) -> None:
    layer = get_channel_layer()
    if not layer:
        return
    try:
        async_to_sync(layer.group_send)(group, {"type": "broadcast.event", "event": event_type, "payload": payload})
    except Exception:  # pragma: no cover - realtime must not break the request
        logger.exception("Realtime broadcast failed for %s", group)


def request_group(request_id) -> str:
    return f"request_{request_id}"


def user_group(user_id) -> str:
    return f"user_{user_id}"


def conversation_group(conversation_id) -> str:
    return f"conversation_{conversation_id}"


def broadcast_request_event(request_obj) -> None:
    broadcast(
        request_group(request_obj.id),
        "request.updated",
        {"request_id": str(request_obj.id), "status": request_obj.status, "updated_at": request_obj.updated_at.isoformat()},
    )
