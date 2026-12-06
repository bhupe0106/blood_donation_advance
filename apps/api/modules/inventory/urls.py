from django.urls import path

from modules.inventory import views

app_name = "inventory"

urlpatterns = [
    path("summary/", views.InventorySummaryView.as_view(), name="summary"),
    path("alerts/", views.InventoryAlertsView.as_view(), name="alerts"),
    path("units/", views.BloodUnitListView.as_view(), name="units"),
    path("units/<uuid:unit_id>/", views.BloodUnitDetailView.as_view(), name="unit-detail"),
    path("units/<uuid:unit_id>/discard/", views.DiscardUnitView.as_view(), name="unit-discard"),
    path("units/<uuid:unit_id>/movements/", views.UnitMovementsView.as_view(), name="unit-movements"),
    path("movements/", views.InventoryMovementListView.as_view(), name="movements"),
    path("reservations/", views.ReserveUnitsView.as_view(), name="reservations-create"),
    path("reservations/list/", views.ReservationListView.as_view(), name="reservations-list"),
    path("reservations/<uuid:reservation_id>/<str:action>/", views.ReservationActionView.as_view(), name="reservation-action"),
]
