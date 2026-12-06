"""Idempotency support for critical mutating endpoints."""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta

from django.utils import timezone
from rest_framework.response import Response

from common.exceptions import ConflictError


def _request_hash(request) -> str:
    body = b""
    if hasattr(request, "body") and request.body:
        body = request.body
    elif hasattr(request, "data"):
        body = json.dumps(request.data, sort_keys=True, default=str).encode()
    return hashlib.sha256(body).hexdigest()


def cached_idempotent_response(request, endpoint: str):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not key:
        return None
    if len(key) > 128 or len(key) < 8:
        raise ConflictError("Idempotency-Key must be 8–128 characters.", code="invalid_idempotency_key")
    from common.models import IdempotencyKey

    record = IdempotencyKey.objects.filter(user=request.user, endpoint=endpoint, key=key).first()
    if not record:
        return None
    if record.request_hash != _request_hash(request):
        raise ConflictError(
            "This Idempotency-Key was already used with a different payload.",
            code="idempotency_key_reuse",
        )
    return Response(record.response_body, status=record.response_status)


def store_idempotent_response(request, endpoint: str, response, ttl_hours: int = 24) -> None:
    key = request.headers.get("Idempotency-Key", "").strip()
    if not key or response.status_code >= 500:
        return
    from common.models import IdempotencyKey

    if response.status_code >= 400:
        return
    IdempotencyKey.objects.update_or_create(
        user=request.user,
        endpoint=endpoint,
        key=key,
        defaults={
            "request_hash": _request_hash(request),
            "response_status": response.status_code,
            "response_body": response.data if isinstance(response.data, dict) else {"data": response.data},
            "expires_at": timezone.now() + timedelta(hours=ttl_hours),
        },
    )
