from django.urls import path

from modules.facilities import views

app_name = "facilities"

urlpatterns = [
    path("", views.PublicFacilityListView.as_view(), name="public-list"),
    path("mine/", views.MyFacilitiesView.as_view(), name="mine"),
    path("admin/", views.AdminFacilityListView.as_view(), name="admin-list"),
    path("admin/create/", views.AdminFacilityCreateView.as_view(), name="admin-create"),
    path("<uuid:facility_id>/", views.FacilityDetailView.as_view(), name="detail"),
    path("<uuid:facility_id>/public/", views.PublicFacilityDetailView.as_view(), name="public-detail"),
    path("<uuid:facility_id>/verify/", views.FacilityVerifyView.as_view(), name="verify"),
    path("<uuid:facility_id>/verify-history/", views.FacilityVerificationHistoryView.as_view(), name="verify-history"),
    path("<uuid:facility_id>/staff/", views.FacilityStaffView.as_view(), name="staff"),
    path("<uuid:facility_id>/staff/<uuid:user_id>/", views.FacilityStaffRemoveView.as_view(), name="staff-remove"),
]
