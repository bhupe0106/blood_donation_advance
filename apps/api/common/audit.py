"""Append-only audit logging for sensitive operations."""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def log_audit(
    *,
    actor,
    action: str,
    entity_type: str = "",
    entity_id: str = "",
    metadata: dict[str, Any] | None = None,
    request=None,
):
    """Write an immutable audit record. Never raises into business flows.

    Returns the created ``AuditLog`` when available, otherwise ``None``.
    """
    try:
        from modules.security.models import AuditLog

        ip = None
        request_id = ""
        if request is not None:
            from common.http import client_ip

            ip = client_ip(request)
            request_id = getattr(request, "request_id", "")
        return AuditLog.objects.create(
            actor=actor if getattr(actor, "is_authenticated", False) else None,
            action=action,
            entity_type=entity_type[:80],
            entity_id=str(entity_id)[:80],
            metadata=_redact(metadata or {}),
            ip_address=ip,
            request_id=request_id[:64],
        )
    except Exception:  # pragma: no cover - audit must not break the request
        logger.exception("Failed to write audit log for action=%s", action)
        return None


SENSITIVE_KEYS = ("password", "otp", "token", "secret", "authorization", "refresh")


def _redact(data: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if any(s in key.lower() for s in SENSITIVE_KEYS):
            cleaned[key] = "[redacted]"
        elif isinstance(value, dict):
            cleaned[key] = _redact(value)
        elif isinstance(value, (str, int, float, bool)) or value is None:
            cleaned[key] = value
        elif isinstance(value, list):
            cleaned[key] = [str(v)[:200] for v in value[:20]]
        else:
            cleaned[key] = str(value)[:200]
    return cleaned
