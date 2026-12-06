from django.urls import path

from modules.messaging import views

app_name = "messaging"

urlpatterns = [
    path("conversations/", views.ConversationListView.as_view(), name="conversations"),
    path("requests/<uuid:request_id>/conversation/", views.RequestConversationView.as_view(), name="request-conversation"),
    path("conversations/<uuid:conversation_id>/messages/", views.MessageListView.as_view(), name="messages"),
    path("conversations/<uuid:conversation_id>/read/", views.MarkConversationReadView.as_view(), name="read"),
]
