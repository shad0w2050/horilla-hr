from django.urls import path

from . import views

urlpatterns = [
    path("licenses/", views.SecurityLicenseAPIView.as_view(), name="ragnar-license-list"),
    path("licenses/<int:pk>/", views.SecurityLicenseAPIView.as_view(), name="ragnar-license-detail"),
    path(
        "licenses/<int:pk>/verify/",
        views.SecurityLicenseVerifyAPIView.as_view(),
        name="ragnar-license-verify",
    ),
    path(
        "background-checks/",
        views.BackgroundCheckAPIView.as_view(),
        name="ragnar-bgcheck-list",
    ),
    path(
        "background-checks/<int:pk>/",
        views.BackgroundCheckAPIView.as_view(),
        name="ragnar-bgcheck-detail",
    ),
    path("training/", views.TrainingRecordAPIView.as_view(), name="ragnar-training-list"),
    path("training/<int:pk>/", views.TrainingRecordAPIView.as_view(), name="ragnar-training-detail"),
    path(
        "compliance-alerts/",
        views.ComplianceAlertAPIView.as_view(),
        name="ragnar-compliance-alerts",
    ),
    path(
        "personnel/<int:pk>/evaluate-eligibility/",
        views.GuardEligibilityEvaluateAPIView.as_view(),
        name="ragnar-evaluate-eligibility",
    ),
]
