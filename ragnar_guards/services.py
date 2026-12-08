"""Transactional business services for security personnel registration, transfers, and separation."""

from datetime import date
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from employee.models import Employee, EmployeeWorkInformation
from ragnar_org.models import Branch

from .models import (
    GuardProfile,
    PersonnelDocumentRecord,
    PersonnelHistory,
    PersonnelNumberSequence,
    SecurityRank,
)


@transaction.atomic
def allocate_personnel_number(branch: Branch, year: Optional[int] = None) -> str:
    """Atomically allocate the next RSG-<BRANCH>-<YEAR>-<SEQ> personnel number."""
    seq_year = year or timezone.localdate().year
    seq_obj, _ = PersonnelNumberSequence.objects.select_for_update().get_or_create(
        branch=branch,
        year=seq_year,
        defaults={"last_sequence": 0},
    )
    seq_obj.last_sequence += 1
    seq_obj.save(update_fields=["last_sequence"])
    return f"RSG-{branch.code}-{seq_year}-{seq_obj.last_sequence:05d}"


@transaction.atomic
def register_guard_profile(
    *,
    employee: Employee,
    branch: Branch,
    rank: SecurityRank,
    employment_status: str = GuardProfile.STATUS_PROBATIONARY,
    hire_date: Optional[date] = None,
    recorded_by=None,
    firearm_authorized: bool = False,
    notes: str = "",
) -> GuardProfile:
    """Create a GuardProfile linked 1:1 to Employee and log initial PersonnelHistory."""
    if GuardProfile.objects.filter(employee=employee).exists():
        raise ValidationError("This employee already has a GuardProfile.")

    effective_hire = hire_date or timezone.localdate()
    profile = GuardProfile.objects.create(
        employee=employee,
        branch=branch,
        rank=rank,
        employment_status=employment_status,
        hire_date=effective_hire,
        firearm_authorized=firearm_authorized,
        notes=notes,
    )
    # Keep authoritative work info company aligned when missing
    work_info = getattr(employee, "employee_work_info", None)
    if work_info and not work_info.company_id_id:
        work_info.company_id = branch.company
        work_info.save(update_fields=["company_id"])
    elif not work_info:
        EmployeeWorkInformation.objects.create(
            employee_id=employee,
            company_id=branch.company,
            date_joining=effective_hire,
        )

    PersonnelHistory.objects.create(
        guard_profile=profile,
        event_type=PersonnelHistory.EVENT_HIRED,
        new_branch=branch,
        new_rank=rank,
        new_status=employment_status,
        effective_date=effective_hire,
        reason="Initial guard registration",
        recorded_by=recorded_by,
    )
    return profile


@transaction.atomic
def transfer_guard_branch(
    *,
    profile: GuardProfile,
    new_branch: Branch,
    effective_date: Optional[date] = None,
    reason: str = "",
    recorded_by=None,
) -> GuardProfile:
    """Transfer a guard to a new branch while preserving full PersonnelHistory."""
    if profile.is_separated:
        raise ValidationError("Separated personnel cannot be transferred.")
    if profile.branch_id == new_branch.id:
        raise ValidationError("Guard is already assigned to this branch.")
    if new_branch.company_id != profile.branch.company_id:
        raise ValidationError("Cross-company transfers are not permitted.")

    old_branch = profile.branch
    profile.branch = new_branch
    profile.save()

    PersonnelHistory.objects.create(
        guard_profile=profile,
        event_type=PersonnelHistory.EVENT_BRANCH_TRANSFER,
        previous_branch=old_branch,
        new_branch=new_branch,
        previous_rank=profile.rank,
        new_rank=profile.rank,
        previous_status=profile.employment_status,
        new_status=profile.employment_status,
        effective_date=effective_date or timezone.localdate(),
        reason=reason or "Branch transfer",
        recorded_by=recorded_by,
    )
    return profile


@transaction.atomic
def separate_guard(
    *,
    profile: GuardProfile,
    separation_status: str,
    separation_date: Optional[date] = None,
    reason: str = "",
    recorded_by=None,
) -> GuardProfile:
    """Mark a guard separated, deactivate authoritative Employee, and log immutable history."""
    if separation_status not in GuardProfile.SEPARATED_STATUSES:
        raise ValidationError(
            f"Invalid separation status '{separation_status}'. Must be one of {sorted(GuardProfile.SEPARATED_STATUSES)}."
        )
    if not reason or not reason.strip():
        raise ValidationError("Separation reason is required.")

    eff_date = separation_date or timezone.localdate()
    prev_status = profile.employment_status

    profile.employment_status = separation_status
    profile.separation_date = eff_date
    profile.separation_reason = reason.strip()
    profile.is_active = False
    profile.save()

    Employee.objects.filter(pk=profile.employee_id).update(is_active=False)

    PersonnelHistory.objects.create(
        guard_profile=profile,
        event_type=PersonnelHistory.EVENT_SEPARATED,
        previous_branch=profile.branch,
        new_branch=profile.branch,
        previous_rank=profile.rank,
        new_rank=profile.rank,
        previous_status=prev_status,
        new_status=separation_status,
        effective_date=eff_date,
        reason=reason.strip(),
        recorded_by=recorded_by,
    )
    return profile


@transaction.atomic
def verify_personnel_document(
    *,
    doc_record: PersonnelDocumentRecord,
    verification_status: str,
    verified_by,
    notes: str = "",
) -> PersonnelDocumentRecord:
    """Verify or reject a personnel document; prevents self-verification."""
    if verification_status not in {
        PersonnelDocumentRecord.VERIFY_VERIFIED,
        PersonnelDocumentRecord.VERIFY_REJECTED,
        PersonnelDocumentRecord.VERIFY_EXPIRED,
    }:
        raise ValidationError("Unsupported verification status.")
    if (
        verified_by is not None
        and doc_record.guard_profile.employee.employee_user_id_id == verified_by.id
    ):
        raise ValidationError("Personnel cannot verify their own compliance documents.")

    doc_record.verification_status = verification_status
    doc_record.verified_by = verified_by
    doc_record.verified_at = timezone.now()
    doc_record.verification_notes = notes
    doc_record.save()
    return doc_record
