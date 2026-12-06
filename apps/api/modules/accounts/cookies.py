"""Refresh-token cookie helpers (httpOnly, scoped to auth endpoints)."""
from django.conf import settings
from rest_framework.response import Response


def set_refresh_cookie(response: Response, raw_refresh: str) -> Response:
    max_age = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        raw_refresh,
        max_age=max_age,
        path=settings.REFRESH_COOKIE_PATH,
        secure=settings.REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )
    return response


def clear_refresh_cookie(response: Response) -> Response:
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )
    return response


def read_refresh_cookie(request) -> str:
    return request.COOKIES.get(settings.REFRESH_COOKIE_NAME, "")
