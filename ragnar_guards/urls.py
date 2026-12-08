"""URL routes for ragnar_guards mounted under /api/v1/."""

from django.urls import path

from . import views

urlpatterns = [
    path("ranks/", views.SecurityRankAPIView.as_view(), name="ragnar-rank-list"),
    path("ranks/<int:pk>/", views.SecurityRankAPIView.as_view(), name="ragnar-rank-detail"),
    path("personnel/", views.GuardProfileAPIView.as_view(), name="ragnar-personnel-list"),
    path(
        "personnel/<int:pk>/",
        views.GuardProfileAPIView.as_view(),
        name="ragnar-personnel-detail",
    ),
    path(
        "personnel/<int:pk>/transfer/",
        views.GuardTransferAPIView.as_view(),
        name="ragnar-personnel-transfer",
    ),
    path(
        "personnel/<int:pk>/separate/",
        views.GuardSeparateAPIView.as_view(),
        name="ragnar-personnel-separate",
    ),
    path(
        "personnel/<int:pk>/history/",
        views.PersonnelHistoryAPIView.as_view(),
        name="ragnar-personnel-history",
    ),
    path(
        "personnel-documents/",
        views.PersonnelDocumentRecordAPIView.as_view(),
        name="ragnar-personnel-document-list",
    ),
    path(
        "personnel-documents/<int:pk>/",
        views.PersonnelDocumentRecordAPIView.as_view(),
        name="ragnar-personnel-document-detail",
    ),
    path(
        "personnel-documents/<int:pk>/verify/",
        views.PersonnelDocumentVerifyAPIView.as_view(),
        name="ragnar-personnel-document-verify",
    ),
]
