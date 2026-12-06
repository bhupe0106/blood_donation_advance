from django.urls import path

from modules.notifications import views

app_name = "notifications"

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="list"),
    path("unread-count/", views.UnreadCountView.as_view(), name="unread-count"),
    path("read-all/", views.MarkAllReadView.as_view(), name="read-all"),
    path("<uuid:notification_id>/read/", views.MarkReadView.as_view(), name="read"),
    path("preferences/", views.PreferenceView.as_view(), name="preferences"),
    path("deliveries/", views.DeliveryListView.as_view(), name="deliveries"),
    path("push/subscribe/", views.PushSubscribeView.as_view(), name="push-subscribe"),
]
