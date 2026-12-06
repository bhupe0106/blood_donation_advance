from django.urls import path

from modules.analytics import views

app_name = "analytics"

urlpatterns = [
    path("donor/", views.DonorAnalyticsView.as_view(), name="donor"),
    path("requester/", views.RequesterAnalyticsView.as_view(), name="requester"),
    path("hospital/", views.HospitalAnalyticsView.as_view(), name="hospital"),
    path("blood-bank/", views.BloodBankAnalyticsView.as_view(), name="blood-bank"),
    path("volunteer/", views.VolunteerAnalyticsView.as_view(), name="volunteer"),
    path("admin/", views.AdminAnalyticsView.as_view(), name="admin"),
    path("public/", views.PublicStatsView.as_view(), name="public"),
    path("forecast/", views.ForecastView.as_view(), name="forecast"),
    path("forecast/train/", views.ForecastTrainView.as_view(), name="forecast-train"),
]
