"""Horilla sidebar integration for Ragnar Security workspaces."""

from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

from ragnar_org.permissions import get_allowed_branch_ids

MENU = _("Ragnar Security")
IMG_SRC = "images/ui/company.svg"


def _has_scope(request, scopes):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return bool(get_allowed_branch_ids(user, role_scopes=scopes))


def hr_workspace_accessibility(request, submenu, user_perms, *args, **kwargs):
    return _has_scope(request, ["hr", "management"])


def ops_workspace_accessibility(request, submenu, user_perms, *args, **kwargs):
    return _has_scope(request, ["operations", "management"])


def finance_workspace_accessibility(request, submenu, user_perms, *args, **kwargs):
    return _has_scope(request, ["finance", "management"])


def management_workspace_accessibility(request, submenu, user_perms, *args, **kwargs):
    return _has_scope(request, ["management"])


def employee_workspace_accessibility(request, submenu, user_perms, *args, **kwargs):
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated)


SUBMENUS = [
    {
        "menu": _("HR Workspace"),
        "redirect": reverse_lazy("ragnar-workspace", kwargs={"workspace": "hr"}),
        "accessibility": "ragnar_governance.sidebar.hr_workspace_accessibility",
    },
    {
        "menu": _("Operations Workspace"),
        "redirect": reverse_lazy("ragnar-workspace", kwargs={"workspace": "operations"}),
        "accessibility": "ragnar_governance.sidebar.ops_workspace_accessibility",
    },
    {
        "menu": _("Finance & Payroll Workspace"),
        "redirect": reverse_lazy("ragnar-workspace", kwargs={"workspace": "finance"}),
        "accessibility": "ragnar_governance.sidebar.finance_workspace_accessibility",
    },
    {
        "menu": _("Executive Workspace"),
        "redirect": reverse_lazy("ragnar-workspace", kwargs={"workspace": "management"}),
        "accessibility": "ragnar_governance.sidebar.management_workspace_accessibility",
    },
    {
        "menu": _("Guard Self-Service"),
        "redirect": reverse_lazy("ragnar-workspace", kwargs={"workspace": "employee"}),
        "accessibility": "ragnar_governance.sidebar.employee_workspace_accessibility",
    },
]
