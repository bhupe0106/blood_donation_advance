from django.urls import path

from modules.donation_camps import views

app_name = "donation_camps"

urlpatterns = [
    path("", views.CampListView.as_view(), name="list"),
    path("create/", views.CampCreateView.as_view(), name="create"),
    path("my-registrations/", views.MyCampRegistrationsView.as_view(), name="my-registrations"),
    path("<uuid:camp_id>/", views.CampDetailView.as_view(), name="detail"),
    path("<uuid:camp_id>/submit/", views.CampSubmitView.as_view(), name="submit"),
    path("<uuid:camp_id>/verify/", views.CampVerifyView.as_view(), name="verify"),
    path("<uuid:camp_id>/register/", views.CampRegisterView.as_view(), name="register"),
    path("<uuid:camp_id>/registrations/", views.CampRegistrationsView.as_view(), name="registrations"),
    path("<uuid:camp_id>/attendance/", views.CampAttendanceView.as_view(), name="attendance"),
    path("<uuid:camp_id>/analytics/", views.CampAnalyticsView.as_view(), name="analytics"),
    path("<uuid:camp_id>/cancel/", views.CampCancelView.as_view(), name="cancel"),
]
