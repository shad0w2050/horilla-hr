"""Transactional deployment, scheduling conflict detection, relief, and DOLE timekeeping services."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ragnar_compliance.services import evaluate_guard_eligibility
from ragnar_guards.models import GuardProfile
from ragnar_org.models import SecurityPost

from .models import (
    AttendanceReconciliation,
    DeploymentHistory,
    DutySchedule,
    GuardAssignment,
    ReliefAssignment,
)

MANILA_TZ = ZoneInfo("Asia/Manila")


def _combine_local_dt(duty_date: date, start_t: time, end_t: time, tz_name: str = "Asia/Manila"):
    tz = ZoneInfo(tz_name or "Asia/Manila")
    start_dt = datetime.combine(duty_date, start_t, tzinfo=tz)
    end_date = duty_date + timedelta(days=1) if end_t <= start_t else duty_date
    end_dt = datetime.combine(end_date, end_t, tzinfo=tz)
    return start_dt, end_dt


def detect_schedule_conflicts(
    guard_profile: GuardProfile,
    start_datetime: datetime,
    end_datetime: datetime,
    exclude_schedule_id: Optional[int] = None,
):
    """Return conflicting active schedules overlapping [start_datetime, end_datetime)."""
    qs = DutySchedule.objects.filter(
        guard_profile=guard_profile,
        is_active=True,
        schedule_status__in=DutySchedule.ACTIVE_CONFLICT_STATUSES,
        start_datetime__lt=end_datetime,
        end_datetime__gt=start_datetime,
    )
    if exclude_schedule_id:
        qs = qs.exclude(pk=exclude_schedule_id)
    return qs


@transaction.atomic
def create_guard_assignment(
    *,
    guard_profile: GuardProfile,
    security_post: SecurityPost,
    start_date: date,
    end_date: Optional[date] = None,
    assignment_type: str = GuardAssignment.TYPE_REGULAR,
    assigned_by=None,
    auto_approve: bool = False,
    approved_by=None,
    reason: str = "",
    notes: str = "",
) -> GuardAssignment:
    """Create a GuardAssignment after enforcing RA 11917 eligibility and overlap checks."""
    # Lock guard row to prevent concurrent invalid assignment races
    guard_profile = GuardProfile.objects.select_for_update().get(pk=guard_profile.pk)

    assessment = evaluate_guard_eligibility(
        guard_profile,
        target_post=security_post,
        as_of_date=start_date,
        persist=True,
        assessed_by=assigned_by,
    )
    if not assessment.is_eligible:
        raise ValidationError(
            "Guard is not eligible for deployment: " + "; ".join(assessment.blocking_reasons)
        )

    # Detect overlapping regular assignments unless reliever/temporary override explicitly noted
    if assignment_type == GuardAssignment.TYPE_REGULAR:
        existing = GuardAssignment.objects.filter(
            guard_profile=guard_profile,
            is_active=True,
            approval_status=GuardAssignment.APPROVAL_APPROVED,
        )
        for item in existing:
            item_end = item.end_date or date.max
            cand_end = end_date or date.max
            if item.start_date <= cand_end and start_date <= item_end:
                raise ValidationError(
                    f"Guard already has an active overlapping regular assignment at {item.security_post}."
                )

    status_val = GuardAssignment.APPROVAL_PENDING
    approved_at = None
    final_approver = None
    if auto_approve:
        if (
            approved_by is not None
            and guard_profile.employee.employee_user_id_id == approved_by.id
        ):
            raise ValidationError("Personnel cannot approve their own deployment assignment.")
        status_val = GuardAssignment.APPROVAL_APPROVED
        approved_at = timezone.now()
        final_approver = approved_by or assigned_by

    assignment = GuardAssignment.objects.create(
        guard_profile=guard_profile,
        security_post=security_post,
        assignment_type=assignment_type,
        start_date=start_date,
        end_date=end_date,
        approval_status=status_val,
        assigned_by=assigned_by,
        approved_by=final_approver,
        approved_at=approved_at,
        reason=reason,
        notes=notes,
    )

    DeploymentHistory.objects.create(
        guard_profile=guard_profile,
        assignment=assignment,
        security_post=security_post,
        client_site=security_post.client_site,
        branch=security_post.client_site.branch,
        action=(
            DeploymentHistory.ACTION_APPROVED
            if status_val == GuardAssignment.APPROVAL_APPROVED
            else DeploymentHistory.ACTION_ASSIGNED
        ),
        effective_date=start_date,
        end_date=end_date,
        notes=reason or f"Assignment created ({assignment_type})",
        recorded_by=assigned_by,
    )
    return assignment


@transaction.atomic
def approve_guard_assignment(*, assignment: GuardAssignment, approved_by) -> GuardAssignment:
    if (
        approved_by is not None
        and assignment.guard_profile.employee.employee_user_id_id == approved_by.id
    ):
        raise ValidationError("Personnel cannot approve their own deployment assignment.")
    if assignment.approval_status != GuardAssignment.APPROVAL_PENDING:
        raise ValidationError("Only pending assignments can be approved.")

    assessment = evaluate_guard_eligibility(
        assignment.guard_profile,
        target_post=assignment.security_post,
        as_of_date=assignment.start_date,
        persist=True,
        assessed_by=approved_by,
    )
    if not assessment.is_eligible:
        raise ValidationError(
            "Assignment cannot be approved; guard failed eligibility: "
            + "; ".join(assessment.blocking_reasons)
        )

    assignment.approval_status = GuardAssignment.APPROVAL_APPROVED
    assignment.approved_by = approved_by
    assignment.approved_at = timezone.now()
    assignment.save()

    DeploymentHistory.objects.create(
        guard_profile=assignment.guard_profile,
        assignment=assignment,
        security_post=assignment.security_post,
        client_site=assignment.security_post.client_site,
        branch=assignment.security_post.client_site.branch,
        action=DeploymentHistory.ACTION_APPROVED,
        effective_date=assignment.start_date,
        end_date=assignment.end_date,
        notes="Assignment approved",
        recorded_by=approved_by,
    )
    return assignment


@transaction.atomic
def create_duty_schedule(
    *,
    guard_profile: GuardProfile,
    security_post: SecurityPost,
    duty_date: date,
    start_time: time,
    end_time: time,
    assignment: Optional[GuardAssignment] = None,
    is_rest_day: bool = False,
    holiday_type: str = DutySchedule.HOLIDAY_NONE,
    is_overtime_authorized: bool = False,
    notes: str = "",
    created_by=None,
) -> DutySchedule:
    """Schedule a guard duty shift with atomic eligibility and double-booking checks."""
    guard_profile = GuardProfile.objects.select_for_update().get(pk=guard_profile.pk)

    assessment = evaluate_guard_eligibility(
        guard_profile,
        target_post=security_post,
        as_of_date=duty_date,
        persist=False,
        assessed_by=created_by,
    )
    if not assessment.is_eligible:
        raise ValidationError(
            "Cannot schedule ineligible guard: " + "; ".join(assessment.blocking_reasons)
        )

    tz_name = security_post.client_site.branch.timezone_name or "Asia/Manila"
    start_dt, end_dt = _combine_local_dt(duty_date, start_time, end_time, tz_name)

    conflicts = detect_schedule_conflicts(guard_profile, start_dt, end_dt)
    if conflicts.exists():
        conflict = conflicts.first()
        raise ValidationError(
            f"Double booking detected: guard is already scheduled at {conflict.security_post} "
            f"from {conflict.start_datetime} to {conflict.end_datetime}."
        )

    schedule = DutySchedule.objects.create(
        guard_profile=guard_profile,
        security_post=security_post,
        assignment=assignment,
        duty_date=duty_date,
        start_time=start_time,
        end_time=end_time,
        start_datetime=start_dt,
        end_datetime=end_dt,
        is_rest_day=is_rest_day,
        holiday_type=holiday_type,
        is_overtime_authorized=is_overtime_authorized,
        notes=notes,
    )
    return schedule


@transaction.atomic
def assign_and_approve_reliever(
    *,
    absent_schedule: DutySchedule,
    reliever_guard: GuardProfile,
    relief_reason: str,
    approved_by,
    notes: str = "",
) -> ReliefAssignment:
    """Assign and approve a reliever guard after validating eligibility and conflict-free schedule."""
    if absent_schedule.guard_profile_id == reliever_guard.id:
        raise ValidationError("Reliever guard cannot be the same as the absent guard.")
    if (
        approved_by is not None
        and reliever_guard.employee.employee_user_id_id == approved_by.id
    ):
        raise ValidationError("Personnel cannot approve their own relief assignment.")

    reliever_schedule = create_duty_schedule(
        guard_profile=reliever_guard,
        security_post=absent_schedule.security_post,
        duty_date=absent_schedule.duty_date,
        start_time=absent_schedule.start_time,
        end_time=absent_schedule.end_time,
        is_rest_day=False,
        holiday_type=absent_schedule.holiday_type,
        is_overtime_authorized=absent_schedule.is_overtime_authorized,
        notes=f"Relief cover for {absent_schedule.guard_profile.personnel_number}",
        created_by=approved_by,
    )

    absent_schedule.schedule_status = DutySchedule.STATUS_RELIEVED
    absent_schedule.save(update_fields=["schedule_status"])

    relief = ReliefAssignment.objects.create(
        absent_schedule=absent_schedule,
        original_guard=absent_schedule.guard_profile,
        reliever_guard=reliever_guard,
        security_post=absent_schedule.security_post,
        duty_date=absent_schedule.duty_date,
        start_datetime=absent_schedule.start_datetime,
        end_datetime=absent_schedule.end_datetime,
        relief_reason=relief_reason,
        approval_status=ReliefAssignment.APPROVAL_APPROVED,
        approved_by=approved_by,
        approved_at=timezone.now(),
        resulting_schedule=reliever_schedule,
        notes=notes,
    )

    DeploymentHistory.objects.create(
        guard_profile=reliever_guard,
        security_post=absent_schedule.security_post,
        client_site=absent_schedule.security_post.client_site,
        branch=absent_schedule.security_post.client_site.branch,
        action=DeploymentHistory.ACTION_RELIEVER,
        effective_date=absent_schedule.duty_date,
        end_date=absent_schedule.duty_date,
        notes=f"Reliever for {absent_schedule.guard_profile.personnel_number} ({relief_reason})",
        recorded_by=approved_by,
    )
    return relief


@dataclass
class DOLETimeBreakdown:
    regular_minutes: int
    night_diff_minutes: int
    overtime_minutes: int
    night_diff_ot_minutes: int
    late_minutes: int
    undertime_minutes: int
    rest_day_minutes: int
    regular_holiday_minutes: int
    special_holiday_minutes: int


def _overlap_minutes(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> int:
    latest_start = max(a_start, b_start)
    earliest_end = min(a_end, b_end)
    if earliest_end <= latest_start:
        return 0
    return int((earliest_end - latest_start).total_seconds() // 60)


def _night_diff_minutes_in_interval(start_dt: datetime, end_dt: datetime) -> int:
    """Calculate exact overlap with Philippine Labor Code Night Differential window (22:00-06:00)."""
    if end_dt <= start_dt:
        return 0
    local_start = start_dt.astimezone(MANILA_TZ)
    local_end = end_dt.astimezone(MANILA_TZ)
    total = 0
    cursor_date = local_start.date() - timedelta(days=1)
    end_date = local_end.date()
    while cursor_date <= end_date:
        nd_start = datetime.combine(cursor_date, time(22, 0), tzinfo=MANILA_TZ)
        nd_end = datetime.combine(cursor_date + timedelta(days=1), time(6, 0), tzinfo=MANILA_TZ)
        total += _overlap_minutes(local_start, local_end, nd_start, nd_end)
        cursor_date += timedelta(days=1)
    return total


def compute_dole_time_breakdown(
    *,
    clock_in: datetime,
    clock_out: datetime,
    scheduled_start: datetime,
    scheduled_end: datetime,
    is_rest_day: bool = False,
    holiday_type: str = DutySchedule.HOLIDAY_NONE,
    overtime_approved: bool = False,
) -> DOLETimeBreakdown:
    """Deterministic DOLE Labor Code minute classification across midnight, OT, ND, rest day & holidays."""
    if clock_out <= clock_in:
        raise ValidationError("clock_out must be after clock_in.")

    late_minutes = max(0, int((clock_in - scheduled_start).total_seconds() // 60))
    undertime_minutes = max(0, int((scheduled_end - clock_out).total_seconds() // 60))

    effective_start = max(clock_in, scheduled_start)
    scheduled_worked_end = min(clock_out, scheduled_end)
    base_worked_minutes = max(
        0, int((scheduled_worked_end - effective_start).total_seconds() // 60)
    )
    base_nd_minutes = (
        _night_diff_minutes_in_interval(effective_start, scheduled_worked_end)
        if base_worked_minutes > 0
        else 0
    )

    ot_minutes = 0
    nd_ot_minutes = 0
    if overtime_approved and clock_out > scheduled_end:
        ot_start = max(clock_in, scheduled_end)
        ot_minutes = max(0, int((clock_out - ot_start).total_seconds() // 60))
        nd_ot_minutes = _night_diff_minutes_in_interval(ot_start, clock_out)

    rest_day_minutes = base_worked_minutes if is_rest_day else 0
    reg_holiday_minutes = (
        base_worked_minutes
        if holiday_type in {DutySchedule.HOLIDAY_REGULAR, DutySchedule.HOLIDAY_DOUBLE}
        else 0
    )
    spec_holiday_minutes = (
        base_worked_minutes
        if holiday_type == DutySchedule.HOLIDAY_SPECIAL_NON_WORKING
        else 0
    )
    regular_minutes = (
        base_worked_minutes
        if (not is_rest_day and holiday_type in {DutySchedule.HOLIDAY_NONE, DutySchedule.HOLIDAY_SPECIAL_WORKING})
        else 0
    )

    return DOLETimeBreakdown(
        regular_minutes=regular_minutes,
        night_diff_minutes=base_nd_minutes,
        overtime_minutes=ot_minutes,
        night_diff_ot_minutes=nd_ot_minutes,
        late_minutes=late_minutes,
        undertime_minutes=undertime_minutes,
        rest_day_minutes=rest_day_minutes,
        regular_holiday_minutes=reg_holiday_minutes,
        special_holiday_minutes=spec_holiday_minutes,
    )


@transaction.atomic
def reconcile_schedule_attendance(
    *,
    schedule: DutySchedule,
    clock_in: datetime,
    clock_out: datetime,
    source: str = AttendanceReconciliation.SOURCE_BIOMETRIC,
    overtime_approved: bool = False,
    approved_by=None,
    horilla_attendance=None,
) -> AttendanceReconciliation:
    """Compute and store reconciled DOLE attendance minutes for a DutySchedule."""
    breakdown = compute_dole_time_breakdown(
        clock_in=clock_in,
        clock_out=clock_out,
        scheduled_start=schedule.start_datetime,
        scheduled_end=schedule.end_datetime,
        is_rest_day=schedule.is_rest_day,
        holiday_type=schedule.holiday_type,
        overtime_approved=overtime_approved and schedule.is_overtime_authorized,
    )
    rec, _ = AttendanceReconciliation.objects.update_or_create(
        duty_schedule=schedule,
        defaults={
            "guard_profile": schedule.guard_profile,
            "horilla_attendance": horilla_attendance,
            "attendance_date": schedule.duty_date,
            "source": source,
            "clock_in": clock_in,
            "clock_out": clock_out,
            "regular_minutes": breakdown.regular_minutes,
            "night_diff_minutes": breakdown.night_diff_minutes,
            "overtime_minutes": breakdown.overtime_minutes,
            "night_diff_ot_minutes": breakdown.night_diff_ot_minutes,
            "late_minutes": breakdown.late_minutes,
            "undertime_minutes": breakdown.undertime_minutes,
            "rest_day_minutes": breakdown.rest_day_minutes,
            "regular_holiday_minutes": breakdown.regular_holiday_minutes,
            "special_holiday_minutes": breakdown.special_holiday_minutes,
            "overtime_approved": overtime_approved and schedule.is_overtime_authorized,
            "reconciled_status": AttendanceReconciliation.STATUS_RECONCILED,
            "approved_by": approved_by,
            "approved_at": timezone.now(),
        },
    )
    schedule.schedule_status = DutySchedule.STATUS_COMPLETED
    schedule.save(update_fields=["schedule_status"])
    return rec
