"""WebSocket JWT handshake tests."""
from __future__ import annotations

import pytest
from asgiref.sync import sync_to_async
from rest_framework_simplejwt.tokens import RefreshToken

from modules.accounts.ws_auth import JWTAuthMiddleware

pytestmark = pytest.mark.django_db(transaction=True)


async def _run_middleware(scope):
    captured = {}

    async def inner(inner_scope, receive, send):
        captured.update(inner_scope)
        return ("ok", inner_scope)

    await JWTAuthMiddleware(inner)(scope, None, None)
    return captured


def _suspend(user):
    user.is_suspended = True
    user.save(update_fields=["is_suspended"])


def _access_token(user):
    """Create an access token in a sync thread (it writes the outstanding token row)."""
    return str(RefreshToken.for_user(user).access_token)


@pytest.mark.asyncio
async def test_valid_query_token_authenticates_socket(user_factory):
    user = await sync_to_async(user_factory)("donor")
    token = await sync_to_async(_access_token)(user)
    scope = await _run_middleware({"query_string": f"token={token}".encode(), "headers": []})
    assert scope["user"] is not None
    assert str(scope["user"].id) == str(user.id)


@pytest.mark.asyncio
async def test_bearer_header_authenticates_socket(user_factory):
    user = await sync_to_async(user_factory)("donor")
    token = await sync_to_async(_access_token)(user)
    scope = await _run_middleware(
        {
            "query_string": b"",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
        }
    )
    assert scope["user"] is not None
    assert str(scope["user"].id) == str(user.id)


@pytest.mark.asyncio
async def test_invalid_or_missing_token_is_rejected():
    scope = await _run_middleware({"query_string": b"token=not-a-token", "headers": []})
    assert scope["user"] is None
    missing = await _run_middleware({"query_string": b"", "headers": []})
    assert missing["user"] is None


@pytest.mark.asyncio
async def test_suspended_user_is_rejected(user_factory):
    user = await sync_to_async(user_factory)("donor")
    token = await sync_to_async(_access_token)(user)
    await sync_to_async(_suspend)(user)
    scope = await _run_middleware({"query_string": f"token={token}".encode(), "headers": []})
    assert scope["user"] is None
