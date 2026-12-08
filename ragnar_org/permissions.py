"""Branch-level and site-level RBAC scoping helpers for Ragnar Security Group."""

from typing import Iterable, Optional

from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from .models import Branch, ClientSite, UserBranchScope, UserSiteScope


def get_user_branch_scopes(user, role_scopes: Optional[Iterable[str]] = None):
    """Return active UserBranchScope queryset for a user."""
    if not user or not user.is_authenticated:
        return UserBranchScope.objects.none()
    qs = UserBranchScope.objects.filter(user=user, is_active=True)
    if role_scopes:
        qs = qs.filter(role_scope__in=list(role_scopes))
    return qs


def get_allowed_branch_ids(user, role_scopes: Optional[Iterable[str]] = None):
    """Return set of allowed Branch IDs, or None when superuser has unrestricted access."""
    if not user or not user.is_authenticated:
        return set()
    if user.is_superuser:
        return None
    return set(
        get_user_branch_scopes(user, role_scopes=role_scopes).values_list(
            "branch_id", flat=True
        )
    )


def get_allowed_site_ids(user, role_scopes: Optional[Iterable[str]] = None):
    """Return set of allowed ClientSite IDs, or None when user has all-site access in allowed branches."""
    if not user or not user.is_authenticated:
        return set()
    if user.is_superuser:
        return None
    scopes = list(get_user_branch_scopes(user, role_scopes=role_scopes))
    if not scopes:
        return set()
    all_site_branches = {s.branch_id for s in scopes if s.can_manage_all_sites}
    restricted_branches = {s.branch_id for s in scopes if not s.can_manage_all_sites}

    site_ids = set()
    if all_site_branches:
        site_ids.update(
            ClientSite.objects.filter(branch_id__in=all_site_branches).values_list(
                "id", flat=True
            )
        )
    if restricted_branches:
        site_ids.update(
            UserSiteScope.objects.filter(
                user=user,
                is_active=True,
                client_site__branch_id__in=restricted_branches,
            ).values_list("client_site_id", flat=True)
        )
    return site_ids


def filter_queryset_by_branch(
    queryset, user, branch_lookup: str = "branch_id", role_scopes: Optional[Iterable[str]] = None
):
    """Filter any queryset to branches explicitly granted to the user."""
    allowed = get_allowed_branch_ids(user, role_scopes=role_scopes)
    if allowed is None:
        return queryset
    if not allowed:
        return queryset.none()
    return queryset.filter(**{f"{branch_lookup}__in": allowed})


def assert_branch_access(
    user, branch_id: int, role_scopes: Optional[Iterable[str]] = None
) -> None:
    """Raise PermissionDenied if user lacks access to the specified branch."""
    allowed = get_allowed_branch_ids(user, role_scopes=role_scopes)
    if allowed is None:
        return
    if branch_id not in allowed:
        raise PermissionDenied("You do not have access to this branch.")


def assert_site_access(
    user, site: ClientSite, role_scopes: Optional[Iterable[str]] = None
) -> None:
    """Raise PermissionDenied if user lacks branch or site-level access to ClientSite."""
    assert_branch_access(user, site.branch_id, role_scopes=role_scopes)
    allowed_sites = get_allowed_site_ids(user, role_scopes=role_scopes)
    if allowed_sites is not None and site.id not in allowed_sites:
        raise PermissionDenied("You do not have access to this client site.")


class HasBranchScopeAccess(BasePermission):
    """DRF permission requiring superuser or at least one active UserBranchScope."""

    required_role_scopes = None

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        scopes = getattr(view, "required_role_scopes", self.required_role_scopes)
        return get_user_branch_scopes(user, role_scopes=scopes).exists()
