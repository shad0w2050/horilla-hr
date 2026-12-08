from django.urls import path

from . import views

urlpatterns = [
    path("assignments/", views.GuardAssignmentAPIView.as_view(), name="ragnar-assignment-list"),
    path(
        "assignments/<int:pk>/",
        views.GuardAssignmentAPIView.as_view(),
        name="ragnar-assignment-detail",
    ),
    path(
        "assignments/<int:pk>/approve/",
        views.GuardAssignmentApproveAPIView.as_view(),
        name="ragnar-assignment-approve",
    ),
    path(
        "deployments/history/",
        views.DeploymentHistoryAPIView.as_view(),
        name="ragnar-deployment-history",
    ),
    path("schedules/", views.DutyScheduleAPIView.as_view(), name="ragnar-schedule-list"),
    path("relievers/", views.ReliefAssignmentAPIView.as_view(), name="ragnar-reliever-list"),
    path(
        "attendance-reconciliation/biometric-import/",
        views.BiometricAttendanceImportAPIView.as_view(),
        name="ragnar-biometric-import",
    ),
    path(
        "attendance-reconciliation/",
        views.AttendanceReconciliationAPIView.as_view(),
        name="ragnar-attendance-reconciliation",
    ),
]
