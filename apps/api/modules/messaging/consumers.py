"""Authenticated realtime consumers with object-level authorisation."""
from __future__ import annotations

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from common.realtime import conversation_group, request_group, user_group


class BaseConsumer(AsyncJsonWebsocketConsumer):
    async def broadcast_event(self, event):
        await self.send_json({"type": event.get("event"), "payload": event.get("payload", {})})


class NotificationConsumer(BaseConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.group_name = user_group(user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "connected", "payload": {"channel": "notifications"}})

    async def disconnect(self, code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)


class RequestConsumer(BaseConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        request_id = self.scope["url_route"]["kwargs"]["request_id"]
        allowed = await self.can_view(user, request_id)
        if not allowed:
            await self.close(code=4403)
            return
        self.group_name = request_group(request_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "connected", "payload": {"channel": "request", "request_id": str(request_id)}})

    async def disconnect(self, code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    @database_sync_to_async
    def can_view(self, user, request_id):
        from modules.blood_requests.models import BloodRequest, DonorResponse
        from modules.facilities.services import staff_membership

        request_obj = BloodRequest.objects.filter(id=request_id).select_related("facility").first()
        if not request_obj:
            return False
        if user.has_role("super_admin", "regional_admin"):
            return True
        if request_obj.requester_id == user.id or request_obj.assigned_coordinator_id == user.id:
            return True
        if staff_membership(user, request_obj.facility):
            return True
        return DonorResponse.objects.filter(request=request_obj, donor__user=user).exists()


class ConversationConsumer(BaseConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        conversation_id = self.scope["url_route"]["kwargs"]["conversation_id"]
        allowed = await self.can_view(user, conversation_id)
        if not allowed:
            await self.close(code=4403)
            return
        self.group_name = conversation_group(conversation_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "connected", "payload": {"channel": "conversation"}})

    async def disconnect(self, code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    @database_sync_to_async
    def can_view(self, user, conversation_id):
        from modules.messaging.services import can_message_request

        try:
            from modules.messaging.models import Conversation

            conversation = Conversation.objects.select_related("request__facility").get(id=conversation_id)
        except Exception:
            return False
        return can_message_request(user, conversation.request)
