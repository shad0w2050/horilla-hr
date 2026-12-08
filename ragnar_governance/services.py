"""Governance services: sanitized audit logging, MFA verification, and role-separated analytics."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, Optional

from django.conf import settings
from django.db.models import Avg, Count, Sum
from django.utils import timezone

from ragnar_compliance.models import ComplianceAlert, SecurityLicense
from ragnar_deployments.models import (
    AttendanceReconciliation,
    DutySchedule,
    GuardAssignment,
)
from ragnar_guards.models import GuardProfile, PersonnelDocumentRecord
from ragnar_org.models import SecurityPost
from ragnar_org.permissions import get_allowed_branch_ids
from ragnar_payroll_ph.models import PayrollLine, PayrollPeriod

from .mfa import verify_totp
from .models import AuditEvent, PrivilegedMFADevice

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "token",
        "secret",
        "totp_secret",
        "sss_number",
        "philhealth_number",
        "pagibig_number",
        "tin",
        "bank_account_number",
        "authorization",
    }
)


def scrub_sensitive_metadata(payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Redact confidential PII/secrets before persisting AuditEvent metadata."""
    if not payload:
        return {}
    cleaned = {}
    for k, v in payload.items():
        if str(k).lower() in SENSITIVE_KEYS:
            cleaned[k] = "[REDACTED]"
        elif isinstance(v, dict):
            cleaned[k] = scrub_sensitive_metadata(v)
        else:
            cleaned[k] = v
    return cleaned


def log_audit_event(
    *,
    actor=None,
    branch=None,
    event_category: str,
    action: str,
    target_model: str = "",
    target_id: str = "",
    ip_address: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> AuditEvent:
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        branch=branch,
        event_category=event_category,
        action=action,
        target_model=target_model,
        target_id=str(target_id) if target_id else "",
        ip_address=ip_address,
        metadata_json=scrub_sensitive_metadata(metadata),
    )


def user_requires_privileged_mfa(user) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    from ragnar_org.models import UserBranchScope

    return UserBranchScope.objects.filter(
        user=user,
        is_active=True,
        role_scope__in=[
            UserBranchScope.ROLE_HR,
            UserBranchScope.ROLE_FINANCE,
            UserBranchScope.ROLE_MANAGEMENT,
        ],
    ).exists()


def verify_user_mfa_code(user, code: str) -> bool:
    device = PrivilegedMFADevice.objects.filter(user=user, is_verified=True, is_active=True).first()
    if not device:
        return False
    if verify_totp(device.totp_secret, code):
        device.last_used_at = timezone.now()
        device.save(update_fields=["last_used_at"])
        return True
    return False


def get_hr_analytics(user) -> dict:
    allowed = get_allowed_branch_ids(user, role_scopes=["hr", "management"])
    guards = GuardProfile.objects.all()
    docs = PersonnelDocumentRecord.objects.all()
    if allowed is not None:
        guards = guards.filter(branch_id__in=allowed)
        docs = docs.filter(guard_profile__branch_id__in=allowed)

    return {
        "total_guards": guards.count(),
        "active_guards": guards.filter(
            employment_status__in=[
                GuardProfile.STATUS_PROBATIONARY,
                GuardProfile.STATUS_REGULAR,
                GuardProfile.STATUS_RELIEVER_POOL,
            ]
        ).count(),
        "separated_guards": guards.filter(
            employment_status__in=GuardProfile.SEPARATED_STATUSES
        ).count(),
        "pending_document_verifications": docs.filter(
            verification_status=PersonnelDocumentRecord.VERIFY_PENDING
        ).count(),
        "by_branch": list(
            guards.values("branch__code", "branch__name").annotate(count=Count("id"))
        ),
    }


def get_operations_analytics(user) -> dict:
    allowed = get_allowed_branch_ids(user, role_scopes=["operations", "management"])
    posts = SecurityPost.objects.filter(status=SecurityPost.STATUS_ACTIVE, is_active=True)
    assignments = GuardAssignment.objects.filter(
        approval_status=GuardAssignment.APPROVAL_APPROVED, is_active=True
    )
    exceptions = AttendanceReconciliation.objects.filter(
        reconciled_status=AttendanceReconciliation.STATUS_EXCEPTION
    )
    if allowed is not None:
        posts = posts.filter(client_site__branch_id__in=allowed)
        assignments = assignments.filter(guard_profile__branch_id__in=allowed)
        exceptions = exceptions.filter(guard_profile__branch_id__in=allowed)

    required_slots = posts.aggregate(total=Sum("required_headcount_per_shift"))["total"] or 0
    active_assignments = assignments.count()
    return {
        "active_posts": posts.count(),
        "required_shift_headcount": required_slots,
        "approved_active_assignments": active_assignments,
        "attendance_exceptions": exceptions.count(),
    }


def get_compliance_analytics(user, as_of_date: Optional[date] = None) -> dict:
    ref = as_of_date or timezone.localdate()
    allowed = get_allowed_branch_ids(user, role_scopes=["hr", "operations", "management"])
    licenses = SecurityLicense.objects.filter(
        is_active=True, verification_status=SecurityLicense.VERIFY_VERIFIED
    )
    alerts = ComplianceAlert.objects.filter(is_resolved=False)
    if allowed is not None:
        licenses = licenses.filter(guard_profile__branch_id__in=allowed)
        alerts = alerts.filter(guard_profile__branch_id__in=allowed)

    return {
        "expired_lesp_count": licenses.filter(expiry_date__lt=ref).count(),
        "expiring_30_days": licenses.filter(
            expiry_date__gte=ref, expiry_date__lte=ref + timedelta(days=30)
        ).count(),
        "expiring_60_days": licenses.filter(
            expiry_date__gte=ref, expiry_date__lte=ref + timedelta(days=60)
        ).count(),
        "open_compliance_alerts": alerts.count(),
    }


def get_finance_analytics(user) -> dict:
    allowed = get_allowed_branch_ids(user, role_scopes=["finance", "management"])
    lines = PayrollLine.objects.all()
    periods = PayrollPeriod.objects.all()
    if allowed is not None:
        lines = lines.filter(guard_profile__branch_id__in=allowed)
        periods = periods.filter(branch_id__in=allowed)

    agg = lines.aggregate(
        total_gross=Sum("gross_pay"),
        total_deductions=Sum("total_deductions"),
        total_net=Sum("net_pay"),
    )
    return {
        "payroll_periods_count": periods.count(),
        "finalized_or_paid_periods": periods.filter(
            status__in=PayrollPeriod.LOCKED_STATUSES
        ).count(),
        "total_gross_pay": str(agg["total_gross"] or Decimal("0.00")),
        "total_deductions": str(agg["total_deductions"] or Decimal("0.00")),
        "total_net_pay": str(agg["total_net"] or Decimal("0.00")),
    }
