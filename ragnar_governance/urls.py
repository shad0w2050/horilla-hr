from django.urls import path

from . import ui_views, views

urlpatterns = [
    path("evaluations/", views.GuardEvaluationAPIView.as_view(), name="ragnar-evaluations"),
    path("disciplinary-cases/", views.DisciplinaryCaseAPIView.as_view(), name="ragnar-disciplinary-cases"),
    path("analytics/hr/", views.AnalyticsDashboardAPIView.as_view(dashboard_kind="hr"), name="ragnar-analytics-hr"),
    path("analytics/operations/", views.AnalyticsDashboardAPIView.as_view(dashboard_kind="operations"), name="ragnar-analytics-ops"),
    path("analytics/finance/", views.AnalyticsDashboardAPIView.as_view(dashboard_kind="finance"), name="ragnar-analytics-finance"),
    path("analytics/compliance/", views.AnalyticsDashboardAPIView.as_view(dashboard_kind="compliance"), name="ragnar-analytics-compliance"),
    path("analytics/executive/", views.AnalyticsDashboardAPIView.as_view(dashboard_kind="executive"), name="ragnar-analytics-executive"),
    path("audit-events/", views.AuditEventAPIView.as_view(), name="ragnar-audit-events"),
    path("mfa/status/", views.PrivilegedMFAEnrollAPIView.as_view(), name="ragnar-mfa-status"),
    path("mfa/verify/", views.PrivilegedMFAVerifyAPIView.as_view(), name="ragnar-mfa-verify"),
    path("personnel-documents/<int:pk>/download/", views.ProtectedDocumentDownloadAPIView.as_view(), name="ragnar-document-download"),
    path("integrations/shadow-nexus/manifest/", views.ShadowNexusContractAPIView.as_view(), name="ragnar-shadow-nexus-manifest"),
    path("reports/deployments/", views.OperationalReportsAPIView.as_view(report_kind="deployments"), name="ragnar-report-deployments"),
    path("reports/compliance/", views.OperationalReportsAPIView.as_view(report_kind="compliance"), name="ragnar-report-compliance"),
    path("reports/attendance/", views.OperationalReportsAPIView.as_view(report_kind="attendance"), name="ragnar-report-attendance"),
    path("reports/payroll/", views.OperationalReportsAPIView.as_view(report_kind="payroll"), name="ragnar-report-payroll"),
    path("workspaces/guard/<int:pk>/", ui_views.guard_workspace_detail, name="ragnar-guard-detail"),
    path("workspaces/<str:workspace>/", ui_views.workspace_dashboard, name="ragnar-workspace"),
]
