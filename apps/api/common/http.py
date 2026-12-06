"""Client IP extraction that respects the configured proxy topology."""
from django.conf import settings


def client_ip(request) -> str | None:
    if not request:
        return None
    if getattr(settings, "USE_X_FORWARDED_FOR", False):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
