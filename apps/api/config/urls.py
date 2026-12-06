"""LifeLink AI API routes (versioned)."""
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.health import HealthView


class ApiRootView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(
            {
                "service": "LifeLink AI API",
                "version": "v1",
                "tagline": "Every Drop Connects a Life",
                "documentation": "/api/docs/",
                "openapi": "/api/schema/",
                "health": "/api/health/",
                "groups": [
                    "auth",
                    "users",
                    "donors",
                    "requests",
                    "matches",
                    "facilities",
                    "inventory",
                    "appointments",
                    "camps",
                    "notifications",
                    "messages",
                    "assistant",
                    "analytics",
                    "admin",
                    "support",
                ],
                "notice": "LifeLink AI supports coordination only. It does not provide medical advice or emergency services.",
            }
        )


api_v1 = [
    path("", ApiRootView.as_view(), name="root"),
    path("auth/", include("modules.accounts.urls")),
    path("donors/", include("modules.donors.urls")),
    path("requests/", include("modules.blood_requests.urls")),
    path("matches/", include("modules.matching.urls")),
    path("facilities/", include("modules.facilities.urls")),
    path("inventory/", include("modules.inventory.urls")),
    path("appointments/", include("modules.appointments.urls")),
    path("camps/", include("modules.donation_camps.urls")),
    path("notifications/", include("modules.notifications.urls")),
    path("messages/", include("modules.messaging.urls")),
    path("assistant/", include("modules.ai_assistant.urls")),
    path("analytics/", include("modules.analytics.urls")),
    path("security/", include("modules.security.urls")),
    path("support/", include("modules.support.urls")),
]

urlpatterns = [
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("api/v1/", include(api_v1)),
    path("admin/", admin.site.urls),
]
