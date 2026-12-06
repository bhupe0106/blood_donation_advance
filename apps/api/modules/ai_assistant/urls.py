from django.urls import path

from modules.ai_assistant import views

app_name = "ai_assistant"

urlpatterns = [
    path("ask/", views.AssistantAskView.as_view(), name="ask"),
    path("faq/", views.FAQView.as_view(), name="faq"),
    path("sessions/", views.SessionListView.as_view(), name="sessions"),
    path("sessions/<uuid:session_id>/", views.SessionDetailView.as_view(), name="session-detail"),
]
