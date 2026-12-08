"""URL routes for ragnar_org mounted under /api/v1/."""

from django.urls import path

from . import views

urlpatterns = [
    path("branches/", views.BranchAPIView.as_view(), name="ragnar-branch-list"),
    path("branches/<int:pk>/", views.BranchAPIView.as_view(), name="ragnar-branch-detail"),
    path(
        "branch-scopes/",
        views.UserBranchScopeAPIView.as_view(),
        name="ragnar-branch-scope-list",
    ),
    path(
        "branch-scopes/<int:pk>/",
        views.UserBranchScopeAPIView.as_view(),
        name="ragnar-branch-scope-detail",
    ),
    path("clients/", views.ClientAccountAPIView.as_view(), name="ragnar-client-list"),
    path(
        "clients/<int:pk>/",
        views.ClientAccountAPIView.as_view(),
        name="ragnar-client-detail",
    ),
    path("sites/", views.ClientSiteAPIView.as_view(), name="ragnar-site-list"),
    path("sites/<int:pk>/", views.ClientSiteAPIView.as_view(), name="ragnar-site-detail"),
    path("posts/", views.SecurityPostAPIView.as_view(), name="ragnar-post-list"),
    path("posts/<int:pk>/", views.SecurityPostAPIView.as_view(), name="ragnar-post-detail"),
    path("site-scopes/", views.UserSiteScopeAPIView.as_view(), name="ragnar-site-scope-create"),
    path(
        "org-hierarchy/",
        views.OrgHierarchyAPIView.as_view(),
        name="ragnar-org-hierarchy",
    ),
]
