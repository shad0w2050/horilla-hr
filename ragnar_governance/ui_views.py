"""Dedicated workspace Django views extending Horilla UI patterns for HR, Ops, Finance, Exec & ESS."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import render

from ragnar_compliance.models import ComplianceAlert
from ragnar_deployments.models import GuardAssignment
from ragnar_guards.models import GuardProfile
from ragnar_org.permissions import get_allowed_branch_ids
from ragnar_payroll_ph.models import PayrollLine, PayrollPeriod

from .models import AuditEvent, DisciplinaryCase
from .services import (
    get_compliance_analytics,
    get_finance_analytics,
    get_hr_analytics,
    get_operations_analytics,
)


@login_required
def workspace_dashboard(request, workspace: str):
    q = (request.GET.get("q") or "").strip()
    status_filter = (request.GET.get("status") or "").strip()
    records_title = "Records"
    headers = []
    rows = []

    if workspace == "hr":
        allowed = get_allowed_branch_ids(request.user, ["hr", "management"])
        if not (request.user.is_superuser or allowed):
            raise PermissionDenied("HR scope required.")
        metrics = {**get_hr_analytics(request.user), **get_compliance_analytics(request.user)}
        qs = GuardProfile.objects.select_related("employee", "branch", "rank").all()
        if allowed is not None:
            qs = qs.filter(branch_id__in=allowed)
        if q:
            qs = qs.filter(
                Q(personnel_number__icontains=q)
                | Q(employee__employee_first_name__icontains=q)
                | Q(employee__employee_last_name__icontains=q)
            )
        if status_filter:
            qs = qs.filter(employment_status=status_filter)
        records_title = "Personnel Registry"
        headers = ["Personnel No.", "Name", "Branch", "Rank", "Status"]
        rows = [
            [
                g.personnel_number,
                g.employee.get_full_name(),
                g.branch.code,
                g.rank.code,
                g.get_employment_status_display(),
            ]
            for g in qs[:50]
        ]

    elif workspace == "operations":
        allowed = get_allowed_branch_ids(request.user, ["operations", "management"])
        if not (request.user.is_superuser or allowed):
            raise PermissionDenied("Operations scope required.")
        metrics = get_operations_analytics(request.user)
        qs = GuardAssignment.objects.select_related(
            "guard_profile", "security_post", "security_post__client_site"
        ).all()
        if allowed is not None:
            qs = qs.filter(guard_profile__branch_id__in=allowed)
        if q:
            qs = qs.filter(
                Q(guard_profile__personnel_number__icontains=q)
                | Q(security_post__post_code__icontains=q)
                | Q(security_post__client_site__name__icontains=q)
            )
        if status_filter:
            qs = qs.filter(approval_status=status_filter)
        records_title = "Site & Post Assignments"
        headers = ["Personnel No.", "Site", "Post", "Type", "Start Date", "Status"]
        rows = [
            [
                a.guard_profile.personnel_number,
                a.security_post.client_site.name,
                a.security_post.post_code,
                a.get_assignment_type_display(),
                str(a.start_date),
                a.get_approval_status_display(),
            ]
            for a in qs[:50]
        ]

    elif workspace == "finance":
        allowed = get_allowed_branch_ids(request.user, ["finance", "management"])
        if not (request.user.is_superuser or allowed):
            raise PermissionDenied("Finance scope required.")
        metrics = get_finance_analytics(request.user)
        qs = PayrollPeriod.objects.select_related("branch").all()
        if allowed is not None:
            qs = qs.filter(branch_id__in=allowed)
        if q:
            qs = qs.filter(period_code__icontains=q)
        if status_filter:
            qs = qs.filter(status=status_filter)
        records_title = "Philippine Payroll Periods"
        headers = ["Period Code", "Branch", "Start", "End", "Pay Date", "Status"]
        rows = [
            [
                p.period_code,
                p.branch.code if p.branch else "ALL",
                str(p.period_start),
                str(p.period_end),
                str(p.pay_date),
                p.get_status_display(),
            ]
            for p in qs[:50]
        ]

    elif workspace == "management":
        allowed = get_allowed_branch_ids(request.user, ["management"])
        if not (request.user.is_superuser or allowed):
            raise PermissionDenied("Management scope required.")
        metrics = {
            **get_hr_analytics(request.user),
            **get_operations_analytics(request.user),
            **get_compliance_analytics(request.user),
        }
        qs = AuditEvent.objects.select_related("actor", "branch").all()
        if allowed is not None:
            qs = qs.filter(branch_id__in=allowed)
        if q:
            qs = qs.filter(Q(action__icontains=q) | Q(target_model__icontains=q))
        if status_filter:
            qs = qs.filter(event_category=status_filter)
        records_title = "Governance Audit Trail"
        headers = ["Occurred At", "Category", "Action", "Target", "Branch"]
        rows = [
            [
                str(ev.occurred_at),
                ev.event_category,
                ev.action,
                f"{ev.target_model}#{ev.target_id}" if ev.target_id else ev.target_model,
                ev.branch.code if ev.branch else "-",
            ]
            for ev in qs[:50]
        ]

    elif workspace == "employee":
        guard = GuardProfile.objects.select_related("branch", "rank").filter(
            employee__employee_user_id=request.user
        ).first()
        metrics = {
            "personnel_number": guard.personnel_number if guard else "N/A",
            "employment_status": guard.get_employment_status_display() if guard else "Unassigned",
            "branch": guard.branch.name if guard else "N/A",
            "rank": guard.rank.name if guard else "N/A",
        }
        records_title = "My Finalized Payslips"
        headers = ["Period Code", "Pay Date", "Days Worked", "Gross Pay", "Deductions", "Net Pay"]
        if guard:
            lines = PayrollLine.objects.select_related("payroll_period").filter(
                guard_profile=guard,
                payroll_period__status__in=PayrollPeriod.LOCKED_STATUSES,
            )
            rows = [
                [
                    ln.payroll_period.period_code,
                    str(ln.payroll_period.pay_date),
                    str(ln.days_worked),
                    str(ln.gross_pay),
                    str(ln.total_deductions),
                    str(ln.net_pay),
                ]
                for ln in lines[:24]
            ]
    else:
        raise PermissionDenied("Unknown workspace.")

    return render(
        request,
        "ragnar/workspace_dashboard.html",
        {
            "workspace": workspace,
            "metrics": metrics,
            "records_title": records_title,
            "headers": headers,
            "rows": rows,
            "q": q,
            "status_filter": status_filter,
        },
    )


@login_required
def guard_workspace_detail(request, pk: int):
    from django.shortcuts import get_object_or_404
    from ragnar_guards.models import PersonnelHistory
    from ragnar_deployments.models import DeploymentHistory
    from ragnar_org.permissions import assert_branch_access

    guard = get_object_or_404(GuardProfile.objects.select_related("employee", "branch", "rank"), pk=pk)
    if guard.employee.employee_user_id_id != request.user.id:
        assert_branch_access(request.user, guard.branch_id, role_scopes=["hr", "operations", "management"])

    history = PersonnelHistory.objects.filter(guard_profile=guard)[:25]
    deployments = DeploymentHistory.objects.filter(guard_profile=guard).select_related("security_post", "client_site")[:25]
    return render(
        request,
        "ragnar/guard_detail.html",
        {"guard": guard, "history": history, "deployments": deployments},
    )
