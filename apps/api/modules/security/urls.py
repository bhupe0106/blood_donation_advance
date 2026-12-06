from django.urls import path

from modules.security import views

app_name = "security"

urlpatterns = [
    path("reports/", views.AbuseReportCreateView.as_view(), name="report-create"),
    path("reports/mine/", views.MyAbuseReportsView.as_view(), name="reports-mine"),
    path("admin/reports/", views.AdminAbuseReportListView.as_view(), name="admin-reports"),
    path("admin/reports/<uuid:report_id>/", views.AdminAbuseReportDetailView.as_view(), name="admin-report-detail"),
    path("admin/risk-signals/", views.RiskSignalListView.as_view(), name="risk-signals"),
    path("admin/risk-signals/<uuid:signal_id>/", views.RiskSignalReviewView.as_view(), name="risk-signal-review"),
    path("admin/queue/", views.ModerationQueueView.as_view(), name="queue"),
    path("admin/audit-logs/", views.AuditLogListView.as_view(), name="audit-logs"),
    path("admin/login-attempts/", views.LoginAttemptListView.as_view(), name="login-attempts"),
]
