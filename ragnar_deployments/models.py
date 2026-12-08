"""Deployment assignments, immutable deployment history, schedules, relievers & DOLE attendance."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import ProtectedError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from attendance.models import Attendance
from base.horilla_company_manager import HorillaCompanyManager
from base.models import EmployeeShift, Roster
from horilla.models import HorillaModel
from ragnar_guards.models import GuardProfile
from ragnar_org.models import Branch, ClientSite, SecurityPost


class GuardAssignment(HorillaModel):
    """Post/site deployment assignment with server-side eligibility & approval workflow."""

    TYPE_REGULAR = "regular"
    TYPE_TEMPORARY = "temporary"
    TYPE_RELIEVER = "reliever"
    TYPE_ACTING_OIC = "acting_oic"
    ASSIGNMENT_TYPE_CHOICES = [
        (TYPE_REGULAR, _("Regular Post Assignment")),
        (TYPE_TEMPORARY, _("Temporary Detail")),
        (TYPE_RELIEVER, _("Reliever Pool Assignment")),
        (TYPE_ACTING_OIC, _("Acting Detachment Commander / OIC")),
    ]

    APPROVAL_PENDING = "pending"
    APPROVAL_APPROVED = "approved"
    APPROVAL_REJECTED = "rejected"
    APPROVAL_ENDED = "ended"
    APPROVAL_CANCELLED = "cancelled"
    APPROVAL_CHOICES = [
        (APPROVAL_PENDING, _("Pending Approval")),
        (APPROVAL_APPROVED, _("Approved / Active")),
        (APPROVAL_REJECTED, _("Rejected")),
        (APPROVAL_ENDED, _("Ended")),
        (APPROVAL_CANCELLED, _("Cancelled")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    security_post = models.ForeignKey(
        SecurityPost,
        on_delete=models.PROTECT,
        related_name="guard_assignments",
    )
    assignment_type = models.CharField(
        max_length=20, choices=ASSIGNMENT_TYPE_CHOICES, default=TYPE_REGULAR
    )
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(null=True, blank=True, db_index=True)
    approval_status = models.CharField(
        max_length=20,
        choices=APPROVAL_CHOICES,
        default=APPROVAL_PENDING,
        db_index=True,
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_guard_assignments",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_guard_assignments",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Guard Assignment")
        verbose_name_plural = _("Guard Assignments")
        ordering = ["-start_date", "-id"]
        indexes = [
            models.Index(
                fields=["guard_profile", "approval_status", "start_date"],
                name="ragnar_assign_grd_st_idx",
            ),
            models.Index(
                fields=["security_post", "approval_status"],
                name="ragnar_assign_post_st_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} -> {self.security_post} ({self.approval_status})"

    def clean(self):
        super().clean()
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError(
                {"end_date": _("Assignment end date cannot precede start date.")}
            )
        if self.guard_profile_id and self.security_post_id:
            if (
                self.guard_profile.branch.company_id
                != self.security_post.client_site.branch.company_id
            ):
                raise ValidationError(
                    _("Guard and Security Post must belong to the same company.")
                )

    def delete(self, *args, **kwargs):
        raise ProtectedError(
            "Guard assignments cannot be deleted; cancel or end the assignment to preserve audit history.",
            [self],
        )


class DeploymentHistory(HorillaModel):
    """Immutable append-only deployment ledger across sites, posts, and transfers."""

    ACTION_ASSIGNED = "assigned"
    ACTION_APPROVED = "approved"
    ACTION_TRANSFERRED = "transferred"
    ACTION_TEMP_DETAIL = "temporary_detail"
    ACTION_RELIEVER = "reliever_cover"
    ACTION_ENDED = "ended"
    ACTION_CANCELLED = "cancelled"
    ACTION_CHOICES = [
        (ACTION_ASSIGNED, _("Assigned")),
        (ACTION_APPROVED, _("Approved")),
        (ACTION_TRANSFERRED, _("Transferred")),
        (ACTION_TEMP_DETAIL, _("Temporary Detail")),
        (ACTION_RELIEVER, _("Reliever Cover")),
        (ACTION_ENDED, _("Ended")),
        (ACTION_CANCELLED, _("Cancelled")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="deployment_history",
    )
    assignment = models.ForeignKey(
        GuardAssignment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="history_logs",
    )
    security_post = models.ForeignKey(
        SecurityPost,
        on_delete=models.PROTECT,
        related_name="deployment_history",
    )
    client_site = models.ForeignKey(
        ClientSite,
        on_delete=models.PROTECT,
        related_name="deployment_history",
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="deployment_history",
    )
    action = models.CharField(max_length=24, choices=ACTION_CHOICES, db_index=True)
    effective_date = models.DateField(default=timezone.localdate)
    end_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_deployment_history",
    )

    objects = HorillaCompanyManager(related_company_field="branch__company")

    class Meta:
        verbose_name = _("Deployment History")
        verbose_name_plural = _("Deployment Histories")
        ordering = ["-effective_date", "-id"]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} @ {self.security_post.post_code} ({self.action})"

    def delete(self, *args, **kwargs):
        raise ProtectedError(
            "Deployment history records are immutable and cannot be deleted.",
            [self],
        )


class DutySchedule(HorillaModel):
    """Scheduled duty shift with exact start/end timestamps for conflict & DOLE evaluation."""

    HOLIDAY_NONE = "none"
    HOLIDAY_REGULAR = "regular"
    HOLIDAY_SPECIAL_NON_WORKING = "special_non_working"
    HOLIDAY_SPECIAL_WORKING = "special_working"
    HOLIDAY_DOUBLE = "double_holiday"
    HOLIDAY_CHOICES = [
        (HOLIDAY_NONE, _("Regular Day")),
        (HOLIDAY_REGULAR, _("Regular Holiday")),
        (HOLIDAY_SPECIAL_NON_WORKING, _("Special Non-Working Holiday")),
        (HOLIDAY_SPECIAL_WORKING, _("Special Working Day")),
        (HOLIDAY_DOUBLE, _("Double Holiday")),
    ]

    STATUS_SCHEDULED = "scheduled"
    STATUS_CONFIRMED = "confirmed"
    STATUS_RELIEVED = "relieved"
    STATUS_COMPLETED = "completed"
    STATUS_ABSENT = "absent"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_SCHEDULED, _("Scheduled")),
        (STATUS_CONFIRMED, _("Confirmed")),
        (STATUS_RELIEVED, _("Relieved")),
        (STATUS_COMPLETED, _("Completed")),
        (STATUS_ABSENT, _("Absent / No-Show")),
        (STATUS_CANCELLED, _("Cancelled")),
    ]

    ACTIVE_CONFLICT_STATUSES = frozenset(
        {STATUS_SCHEDULED, STATUS_CONFIRMED, STATUS_COMPLETED}
    )

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="duty_schedules",
    )
    security_post = models.ForeignKey(
        SecurityPost,
        on_delete=models.PROTECT,
        related_name="duty_schedules",
    )
    assignment = models.ForeignKey(
        GuardAssignment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="duty_schedules",
    )
    shift = models.ForeignKey(
        EmployeeShift,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ragnar_duty_schedules",
    )
    roster_entry = models.OneToOneField(
        Roster,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ragnar_duty_schedule",
    )
    duty_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField(db_index=True)
    is_rest_day = models.BooleanField(default=False)
    holiday_type = models.CharField(
        max_length=24, choices=HOLIDAY_CHOICES, default=HOLIDAY_NONE
    )
    is_overtime_authorized = models.BooleanField(default=False)
    schedule_status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_SCHEDULED, db_index=True
    )
    notes = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Duty Schedule")
        verbose_name_plural = _("Duty Schedules")
        ordering = ["start_datetime"]
        indexes = [
            models.Index(
                fields=["guard_profile", "start_datetime", "end_datetime"],
                name="ragnar_sched_grd_win_idx",
            ),
            models.Index(
                fields=["security_post", "duty_date"],
                name="ragnar_sched_post_dt_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} @ {self.security_post.post_code} on {self.duty_date}"

    def clean(self):
        super().clean()
        if self.start_datetime and self.end_datetime and self.end_datetime <= self.start_datetime:
            raise ValidationError(
                {"end_datetime": _("Schedule end timestamp must be after start timestamp.")}
            )


class ReliefAssignment(HorillaModel):
    """Reliever coverage replacing an absent/relieved scheduled guard."""

    REASON_SICK = "sick_leave"
    REASON_EMERGENCY = "emergency"
    REASON_AWOL = "awol"
    REASON_REASSIGNMENT = "reassignment"
    REASON_OTHER = "other"
    REASON_CHOICES = [
        (REASON_SICK, _("Sick Leave")),
        (REASON_EMERGENCY, _("Emergency Absence")),
        (REASON_AWOL, _("AWOL / No-Show")),
        (REASON_REASSIGNMENT, _("Operational Reassignment")),
        (REASON_OTHER, _("Other")),
    ]

    APPROVAL_PENDING = "pending"
    APPROVAL_APPROVED = "approved"
    APPROVAL_REJECTED = "rejected"
    APPROVAL_CHOICES = [
        (APPROVAL_PENDING, _("Pending")),
        (APPROVAL_APPROVED, _("Approved")),
        (APPROVAL_REJECTED, _("Rejected")),
    ]

    absent_schedule = models.ForeignKey(
        DutySchedule,
        on_delete=models.PROTECT,
        related_name="relief_assignments",
    )
    original_guard = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="relieved_from_duties",
    )
    reliever_guard = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="relief_duties",
    )
    security_post = models.ForeignKey(
        SecurityPost,
        on_delete=models.PROTECT,
        related_name="relief_assignments",
    )
    duty_date = models.DateField(db_index=True)
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField()
    relief_reason = models.CharField(max_length=24, choices=REASON_CHOICES)
    approval_status = models.CharField(
        max_length=20, choices=APPROVAL_CHOICES, default=APPROVAL_PENDING, db_index=True
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_relief_assignments",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    resulting_schedule = models.OneToOneField(
        DutySchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_relief",
    )
    notes = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="reliever_guard__branch__company")

    class Meta:
        verbose_name = _("Relief Assignment")
        verbose_name_plural = _("Relief Assignments")
        ordering = ["-duty_date", "-id"]

    def __str__(self) -> str:
        return f"Relief {self.reliever_guard.personnel_number} for {self.original_guard.personnel_number} ({self.duty_date})"


class AttendanceReconciliation(HorillaModel):
    """Reconciled attendance linking Horilla Attendance/Biometric punches with DOLE hour buckets."""

    SOURCE_BIOMETRIC = "biometric"
    SOURCE_GEOFENCE = "geofence"
    SOURCE_MANUAL = "manual"
    SOURCE_OVERRIDE = "supervisor_override"
    SOURCE_CHOICES = [
        (SOURCE_BIOMETRIC, _("Biometric Import")),
        (SOURCE_GEOFENCE, _("Geofence Mobile Punch")),
        (SOURCE_MANUAL, _("Manual Entry")),
        (SOURCE_OVERRIDE, _("Supervisor Override")),
    ]

    STATUS_PENDING = "pending"
    STATUS_RECONCILED = "reconciled"
    STATUS_EXCEPTION = "exception"
    STATUS_DISPUTED = "disputed"
    STATUS_CHOICES = [
        (STATUS_PENDING, _("Pending Reconciliation")),
        (STATUS_RECONCILED, _("Reconciled")),
        (STATUS_EXCEPTION, _("Exception")),
        (STATUS_DISPUTED, _("Disputed")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="attendance_reconciliations",
    )
    duty_schedule = models.OneToOneField(
        DutySchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_reconciliation",
    )
    horilla_attendance = models.OneToOneField(
        Attendance,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ragnar_reconciliation",
    )
    attendance_date = models.DateField(db_index=True)
    source = models.CharField(
        max_length=24, choices=SOURCE_CHOICES, default=SOURCE_MANUAL
    )
    clock_in = models.DateTimeField(null=True, blank=True)
    clock_out = models.DateTimeField(null=True, blank=True)

    # Exact integer minutes for deterministic Philippine payroll computation
    regular_minutes = models.PositiveIntegerField(default=0)
    night_diff_minutes = models.PositiveIntegerField(default=0)
    overtime_minutes = models.PositiveIntegerField(default=0)
    night_diff_ot_minutes = models.PositiveIntegerField(default=0)
    late_minutes = models.PositiveIntegerField(default=0)
    undertime_minutes = models.PositiveIntegerField(default=0)
    rest_day_minutes = models.PositiveIntegerField(default=0)
    regular_holiday_minutes = models.PositiveIntegerField(default=0)
    special_holiday_minutes = models.PositiveIntegerField(default=0)

    overtime_approved = models.BooleanField(default=False)
    reconciled_status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True
    )
    exception_notes = models.TextField(blank=True, default="")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_attendance_reconciliations",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Attendance Reconciliation")
        verbose_name_plural = _("Attendance Reconciliations")
        ordering = ["-attendance_date", "-id"]
        indexes = [
            models.Index(
                fields=["guard_profile", "attendance_date", "reconciled_status"],
                name="ragnar_attrec_grd_dt_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} - {self.attendance_date} ({self.reconciled_status})"
