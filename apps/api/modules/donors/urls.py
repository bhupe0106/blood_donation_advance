from django.urls import path

from modules.donors import views

app_name = "donors"

urlpatterns = [
    path("me/", views.DonorMeView.as_view(), name="me"),
    path("me/availability/", views.AvailabilityView.as_view(), name="availability"),
    path("me/consent/", views.ConsentView.as_view(), name="consent"),
    path("me/self-screen/", views.SelfScreenView.as_view(), name="self-screen"),
    path("me/donations/", views.DonationHistoryView.as_view(), name="donations"),
    path("me/milestones/", views.MilestonesView.as_view(), name="milestones"),
    path("me/export/", views.DataExportView.as_view(), name="export"),
    path("me/deletion-request/", views.DeletionRequestView.as_view(), name="deletion-request"),
    path("nearby-facilities/", views.NearbyFacilitiesView.as_view(), name="nearby-facilities"),
    path("", views.DonorDirectoryView.as_view(), name="directory"),
    path("<uuid:donor_id>/", views.DonorDetailView.as_view(), name="detail"),
    path("admin/data-requests/", views.AdminDataSubjectRequestListView.as_view(), name="admin-data-requests"),
    path("admin/data-requests/<uuid:request_id>/", views.AdminDataSubjectRequestDetailView.as_view(), name="admin-data-request-detail"),
]
