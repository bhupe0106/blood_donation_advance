"""Liveness/readiness endpoints."""
from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


@method_decorator(never_cache, name="dispatch")
class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        checks = {"database": "ok", "cache": "ok"}
        healthy = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            checks["database"] = "error"
            healthy = False
        try:
            cache.set("health:ping", "1", 10)
            if cache.get("health:ping") != "1":
                raise RuntimeError("cache read failed")
        except Exception:
            checks["cache"] = "error"
            healthy = False
        return Response(
            {
                "status": "ok" if healthy else "unhealthy",
                "service": "lifelink-api",
                "version": "1.0.0",
                "time": timezone.now().isoformat(),
                "checks": checks,
            },
            status=200 if healthy else 503,
        )
