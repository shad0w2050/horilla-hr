from rest_framework import serializers

from .models import (
    AttendanceReconciliation,
    DeploymentHistory,
    DutySchedule,
    GuardAssignment,
    ReliefAssignment,
)


class GuardAssignmentSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )
    post_code = serializers.CharField(source="security_post.post_code", read_only=True)

    class Meta:
        model = GuardAssignment
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "security_post",
            "post_code",
            "assignment_type",
            "start_date",
            "end_date",
            "approval_status",
            "assigned_by",
            "approved_by",
            "approved_at",
            "reason",
            "notes",
            "is_active",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "approval_status",
            "assigned_by",
            "approved_by",
            "approved_at",
            "created_at",
        ]


class DeploymentHistorySerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = DeploymentHistory
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "assignment",
            "security_post",
            "client_site",
            "branch",
            "action",
            "effective_date",
            "end_date",
            "notes",
            "recorded_by",
            "created_at",
        ]
        read_only_fields = fields


class DutyScheduleSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )
    post_code = serializers.CharField(source="security_post.post_code", read_only=True)

    class Meta:
        model = DutySchedule
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "security_post",
            "post_code",
            "assignment",
            "shift",
            "duty_date",
            "start_time",
            "end_time",
            "start_datetime",
            "end_datetime",
            "is_rest_day",
            "holiday_type",
            "is_overtime_authorized",
            "schedule_status",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "start_datetime", "end_datetime", "created_at"]


class ReliefAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReliefAssignment
        fields = [
            "id",
            "absent_schedule",
            "original_guard",
            "reliever_guard",
            "security_post",
            "duty_date",
            "start_datetime",
            "end_datetime",
            "relief_reason",
            "approval_status",
            "approved_by",
            "approved_at",
            "resulting_schedule",
            "notes",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "original_guard",
            "security_post",
            "duty_date",
            "start_datetime",
            "end_datetime",
            "approval_status",
            "approved_by",
            "approved_at",
            "resulting_schedule",
            "created_at",
        ]


class AttendanceReconciliationSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = AttendanceReconciliation
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "duty_schedule",
            "horilla_attendance",
            "attendance_date",
            "source",
            "clock_in",
            "clock_out",
            "regular_minutes",
            "night_diff_minutes",
            "overtime_minutes",
            "night_diff_ot_minutes",
            "late_minutes",
            "undertime_minutes",
            "rest_day_minutes",
            "regular_holiday_minutes",
            "special_holiday_minutes",
            "overtime_approved",
            "reconciled_status",
            "exception_notes",
            "approved_by",
            "approved_at",
        ]
        read_only_fields = [
            "id",
            "regular_minutes",
            "night_diff_minutes",
            "overtime_minutes",
            "night_diff_ot_minutes",
            "late_minutes",
            "undertime_minutes",
            "rest_day_minutes",
            "regular_holiday_minutes",
            "special_holiday_minutes",
            "reconciled_status",
            "approved_by",
            "approved_at",
        ]
