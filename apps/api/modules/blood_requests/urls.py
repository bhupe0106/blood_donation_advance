from django.urls import path

from modules.blood_requests import views

app_name = "blood_requests"

urlpatterns = [
    path("", views.BloodRequestListView.as_view(), name="list"),
    path("sos/", views.EmergencySOSView.as_view(), name="sos"),
    path("invitations/", views.InvitationsView.as_view(), name="invitations"),
    path("<uuid:request_id>/", views.BloodRequestDetailView.as_view(), name="detail"),
    path("<uuid:request_id>/submit/", views.SubmitRequestView.as_view(), name="submit"),
    path("<uuid:request_id>/verify/", views.VerifyRequestView.as_view(), name="verify"),
    path("<uuid:request_id>/reject/", views.RejectRequestView.as_view(), name="reject"),
    path("<uuid:request_id>/cancel/", views.CancelRequestView.as_view(), name="cancel"),
    path("<uuid:request_id>/fulfill/", views.FulfillRequestView.as_view(), name="fulfill"),
    path("<uuid:request_id>/timeline/", views.RequestTimelineView.as_view(), name="timeline"),
    path("<uuid:request_id>/respond/", views.RespondInvitationView.as_view(), name="respond"),
    path("<uuid:request_id>/responses/", views.RequestResponsesView.as_view(), name="responses"),
    path("<uuid:request_id>/assign-coordinator/", views.AssignCoordinatorView.as_view(), name="assign-coordinator"),
]
