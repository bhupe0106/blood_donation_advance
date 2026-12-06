from django.urls import path

from modules.matching import views

app_name = "matching"

urlpatterns = [
    path("requests/<uuid:request_id>/run/", views.RunMatchingView.as_view(), name="run"),
    path("requests/<uuid:request_id>/", views.RequestMatchingView.as_view(), name="request-matching"),
    path("runs/<uuid:run_id>/", views.RunDetailView.as_view(), name="run-detail"),
    path("runs/<uuid:run_id>/invite/", views.InviteCandidatesView.as_view(), name="invite"),
]
