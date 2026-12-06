"""Notification API."""
from __future__ import annotations

from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.notifications.models import Notification, NotificationDelivery, NotificationPreference, PushSubscription
from modules.notifications.serializers import (
    DeliverySerializer,
    NotificationSerializer,
    PreferenceSerializer,
    PreferenceUpdateSerializer,
    PushSubscribeSerializer,
    PushSubscriptionSerializer,
)


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Notification.objects.filter(user=request.user)
        if request.query_params.get("unread") == "true":
            qs = qs.filter(is_read=False)
        priority = request.query_params.get("priority", "")
        if priority:
            qs = qs.filter(priority=priority)
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(body__icontains=search))
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(NotificationSerializer(page, many=True).data)


class UnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                "unread": Notification.objects.filter(user=request.user, is_read=False).count(),
                "critical_unread": Notification.objects.filter(
                    user=request.user, is_read=False, priority__in=["high", "critical"]
                ).count(),
            }
        )


class MarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id):
        Notification.objects.filter(user=request.user, id=notification_id).update(is_read=True)
        return Response({"message": "Marked as read."})


class MarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        count = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({"message": f"Marked {count} notification(s) as read.", "count": count})


class PreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        prefs = NotificationPreference.objects.filter(user=request.user).order_by("channel", "notification_type")
        return Response(PreferenceSerializer(prefs, many=True).data)

    def put(self, request):
        serializer = PreferenceUpdateSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        saved = []
        for item in serializer.validated_data:
            pref, _ = NotificationPreference.objects.update_or_create(
                user=request.user,
                notification_type=item["notification_type"],
                channel=item["channel"],
                defaults={
                    "enabled": item["enabled"],
                    "quiet_hours_start": item.get("quiet_hours_start"),
                    "quiet_hours_end": item.get("quiet_hours_end"),
                },
            )
            saved.append(pref)
        return Response(PreferenceSerializer(saved, many=True).data)


class DeliveryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = NotificationDelivery.objects.select_related("notification").filter(notification__user=request.user)[:100]
        return Response(DeliverySerializer(qs, many=True).data)


class PushSubscribeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PushSubscribeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sub, _ = PushSubscription.objects.update_or_create(
            user=request.user,
            endpoint=serializer.validated_data["endpoint"],
            defaults={
                "p256dh": serializer.validated_data["keys"]["p256dh"][:200],
                "auth": serializer.validated_data["keys"]["auth"][:100],
                "user_agent": request.META.get("HTTP_USER_AGENT", "")[:300],
                "is_active": True,
            },
        )
        return Response(PushSubscriptionSerializer(sub).data, status=status.HTTP_201_CREATED)

    def delete(self, request):
        endpoint = request.data.get("endpoint", "")
        updated = PushSubscription.objects.filter(user=request.user, endpoint=endpoint).update(is_active=False)
        return Response({"deactivated": updated})
