from django.urls import path

from modules.appointments import views

app_name = "appointments"

urlpatterns = [
    path("slots/", views.SlotsView.as_view(), name="slots"),
    path("", views.AppointmentListView.as_view(), name="list"),
    path("<uuid:appointment_id>/", views.AppointmentDetailView.as_view(), name="detail"),
    path("<uuid:appointment_id>/cancel/", views.CancelAppointmentView.as_view(), name="cancel"),
    path("<uuid:appointment_id>/reschedule/", views.RescheduleAppointmentView.as_view(), name="reschedule"),
    path("<uuid:appointment_id>/check-in/", views.CheckInAppointmentView.as_view(), name="check-in"),
    path("<uuid:appointment_id>/complete/", views.CompleteAppointmentView.as_view(), name="complete"),
]
