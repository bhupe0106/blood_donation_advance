"""JWT authentication for WebSocket connections."""
from __future__ import annotations

import logging
from urllib.parse import parse_qs

from channels.db import database_sync_to_async

logger = logging.getLogger(__name__)


@database_sync_to_async
def get_user(user_id):
    from modules.accounts.models import User

    try:
        return User.objects.get(id=user_id, is_active=True, is_suspended=False)
    except User.DoesNotExist:
        return None


class JWTAuthMiddleware:
    """Reads an access token from ``?token=`` (or the Authorization header)."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        scope = dict(scope)
        scope.setdefault("user", None)
        token = ""
        query = parse_qs(scope.get("query_string", b"").decode())
        if query.get("token"):
            token = query["token"][0]
        else:
            for name, value in scope.get("headers", []):
                if name == b"authorization" and value.lower().startswith(b"bearer "):
                    token = value.decode().split(" ", 1)[1]
        if token:
            try:
                from rest_framework_simplejwt.tokens import AccessToken

                validated = AccessToken(token)
                scope["user"] = await get_user(validated["user_id"])
                scope["token"] = validated
            except Exception:
                logger.info("Rejected WebSocket token")
        return await self.inner(scope, receive, send)
