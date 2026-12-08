"""Compliance verification, alert scanning, and deployment eligibility gate services."""

from datetime import date, timedelta
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ragnar_guards.models import GuardProfile
from ragnar_org.models import SecurityPost

from .models import (
    BackgroundCheck,
    ComplianceAlert,
    EligibilityAssessment,
    SecurityLicense,
)


@transaction.atomic
def verify_security_license(
    *,
    license_obj: SecurityLicense,
    verification_status: str,
    verified_by,
) -> SecurityLicense:
    if verification_status not in {
        SecurityLicense.VERIFY_VERIFIED,
        SecurityLicense.VERIFY_REJECTED,
        SecurityLicense.VERIFY_REVOKED,
    }:
        raise ValidationError("Invalid license verification status.")
    if (
        verified_by is not None
        and license_obj.guard_profile.employee.employee_user_id_id == verified_by.id
    ):
        raise ValidationError("Personnel cannot verify their own security license.")
    license_obj.verification_status = verification_status
    license_obj.verified_by = verified_by
    license_obj.verified_at = timezone.now()
    license_obj.save()
    return license_obj


def evaluate_guard_eligibility(
    guard_profile: GuardProfile,
    *,
    target_post: Optional[SecurityPost] = None,
    as_of_date: Optional[date] = None,
    persist: bool = True,
    assessed_by=None,
) -> EligibilityAssessment:
    """Evaluate deployment eligibility; expired LESP, separation, or clearance failure blocks deployment."""
    check_date = as_of_date or timezone.localdate()
    blocking_reasons = []
    warnings = []

    if guard_profile.is_separated:
        blocking_reasons.append(
            f"Personnel status is separated/inactive ({guard_profile.employment_status})."
        )
    elif guard_profile.employment_status in {
        GuardProfile.STATUS_SUSPENDED,
        GuardProfile.STATUS_APPLICANT,
    }:
        blocking_reasons.append(
            f"Employment status '{guard_profile.employment_status}' is not deployable."
        )

    # Check LESP requirement
    if guard_profile.rank.requires_lesp:
        verified_licenses = SecurityLicense.objects.filter(
            guard_profile=guard_profile,
            is_active=True,
            verification_status=SecurityLicense.VERIFY_VERIFIED,
        )
        valid_license = verified_licenses.filter(
            issued_date__lte=check_date,
            expiry_date__gte=check_date,
        ).first()
        if not valid_license:
            expired_exists = verified_licenses.filter(expiry_date__lt=check_date).exists()
            if expired_exists:
                blocking_reasons.append("Security license (LESP) is expired.")
            else:
                blocking_reasons.append("No active verified security license (LESP) on file.")
        else:
            days_left = (valid_license.expiry_date - check_date).days
            if days_left <= valid_license.notify_days_before:
                warnings.append(
                    f"LESP {valid_license.license_number} expires in {days_left} day(s)."
                )

    # Check background clearances
    failed_checks = BackgroundCheck.objects.filter(
        guard_profile=guard_profile,
        is_active=True,
        result=BackgroundCheck.RESULT_FAILED,
    )
    if failed_checks.exists():
        blocking_reasons.append("Personnel has a failed background verification check.")

    expired_clearances = BackgroundCheck.objects.filter(
        guard_profile=guard_profile,
        is_active=True,
        result=BackgroundCheck.RESULT_CLEAR,
        expiry_date__isnull=False,
        expiry_date__lt=check_date,
    )
    if expired_clearances.exists():
        blocking_reasons.append("One or more required background clearances have expired.")

    # Post-specific checks
    if target_post is not None:
        if target_post.status != SecurityPost.STATUS_ACTIVE or not target_post.is_active:
            blocking_reasons.append("Target security post is not active.")
        if target_post.client_site.status != target_post.client_site.STATUS_ACTIVE:
            blocking_reasons.append("Target client site is not active.")
        if guard_profile.rank.rank_order < target_post.minimum_rank_order:
            blocking_reasons.append(
                f"Guard rank level ({guard_profile.rank.rank_order}) is below post requirement ({target_post.minimum_rank_order})."
            )
        if target_post.is_armed:
            if not guard_profile.firearm_authorized:
                blocking_reasons.append(
                    "Armed post requires firearm-authorized personnel."
                )
            else:
                has_valid_firearm_permit = SecurityLicense.objects.filter(
                    guard_profile=guard_profile,
                    is_active=True,
                    verification_status=SecurityLicense.VERIFY_VERIFIED,
                    expiry_date__gte=check_date,
                ).exclude(firearm_permit_no="").filter(
                    firearm_permit_expiry__isnull=True
                ).exists() or SecurityLicense.objects.filter(
                    guard_profile=guard_profile,
                    is_active=True,
                    verification_status=SecurityLicense.VERIFY_VERIFIED,
                    expiry_date__gte=check_date,
                    firearm_permit_expiry__gte=check_date,
                ).exclude(firearm_permit_no="").exists()
                if not has_valid_firearm_permit:
                    warnings.append(
                        "Verify active firearm permit attachment on LESP record before weapon issue."
                    )

    assessment = EligibilityAssessment(
        guard_profile=guard_profile,
        target_post=target_post,
        effective_date=check_date,
        is_eligible=len(blocking_reasons) == 0,
        blocking_reasons=blocking_reasons,
        warnings=warnings,
        assessed_by=assessed_by,
        assessed_at=timezone.now(),
    )
    if persist:
        assessment.save()
    return assessment


@transaction.atomic
def scan_and_generate_compliance_alerts(as_of_date: Optional[date] = None) -> int:
    """Create non-duplicate ComplianceAlert rows for expiring/expired licenses and clearances."""
    ref_date = as_of_date or timezone.localdate()
    created_count = 0

    for lic in SecurityLicense.objects.select_related("guard_profile").filter(
        is_active=True,
        verification_status=SecurityLicense.VERIFY_VERIFIED,
    ):
        if lic.guard_profile.is_separated:
            continue
        alert_type = None
        severity = ComplianceAlert.SEV_WARNING
        msg = ""
        if lic.expiry_date < ref_date:
            alert_type = ComplianceAlert.TYPE_LESP_EXPIRED
            severity = ComplianceAlert.SEV_CRITICAL
            msg = f"LESP {lic.license_number} expired on {lic.expiry_date}."
        elif lic.expiry_date <= ref_date + timedelta(days=lic.notify_days_before):
            alert_type = ComplianceAlert.TYPE_LESP_EXPIRING
            severity = ComplianceAlert.SEV_WARNING
            msg = f"LESP {lic.license_number} expires on {lic.expiry_date}."

        if alert_type:
            _, created = ComplianceAlert.objects.get_or_create(
                guard_profile=lic.guard_profile,
                alert_type=alert_type,
                reference_model="SecurityLicense",
                reference_id=lic.id,
                is_resolved=False,
                defaults={
                    "severity": severity,
                    "due_date": lic.expiry_date,
                    "message": msg,
                },
            )
            if created:
                created_count += 1

    for chk in BackgroundCheck.objects.select_related("guard_profile").filter(
        is_active=True,
        result=BackgroundCheck.RESULT_CLEAR,
        expiry_date__isnull=False,
    ):
        if chk.guard_profile.is_separated:
            continue
        if chk.expiry_date < ref_date:
            _, created = ComplianceAlert.objects.get_or_create(
                guard_profile=chk.guard_profile,
                alert_type=ComplianceAlert.TYPE_CLEARANCE_EXPIRED,
                reference_model="BackgroundCheck",
                reference_id=chk.id,
                is_resolved=False,
                defaults={
                    "severity": ComplianceAlert.SEV_CRITICAL,
                    "due_date": chk.expiry_date,
                    "message": f"{chk.get_check_type_display()} expired on {chk.expiry_date}.",
                },
            )
            if created:
                created_count += 1

    return created_count
