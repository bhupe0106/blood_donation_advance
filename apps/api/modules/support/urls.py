from django.urls import path

from modules.support import views

app_name = "support"

urlpatterns = [
    path("tickets/", views.TicketListView.as_view(), name="tickets"),
    path("tickets/<uuid:ticket_id>/", views.TicketDetailView.as_view(), name="ticket-detail"),
    path("tickets/<uuid:ticket_id>/comments/", views.TicketCommentView.as_view(), name="ticket-comments"),
    path("admin/tickets/", views.AdminTicketListView.as_view(), name="admin-tickets"),
    path("admin/tickets/<uuid:ticket_id>/", views.AdminTicketUpdateView.as_view(), name="admin-ticket-update"),
]
