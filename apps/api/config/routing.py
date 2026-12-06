"""WebSocket URL routing."""
from django.urls import path

from modules.accounts.ws_auth import JWTAuthMiddleware
from modules.messaging.consumers import ConversationConsumer, NotificationConsumer, RequestConsumer

websocket_urlpatterns = [
    path("ws/notifications/", NotificationConsumer.as_asgi()),
    path("ws/requests/<uuid:request_id>/", RequestConsumer.as_asgi()),
    path("ws/conversations/<uuid:conversation_id>/", ConversationConsumer.as_asgi()),
]


def apply_auth(application):
    return JWTAuthMiddleware(application)
