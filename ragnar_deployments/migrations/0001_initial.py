# Generated manually for Ragnar Security Workforce Management System (Phase 2-3)

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("attendance", "0001_initial"),
        ("base", "0025_forcepasswordchangesetting"),
        ("ragnar_guards", "0001_initial"),
        ("ragnar_org", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="GuardAssignment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("assignment_type", models.CharField(choices=[("regular", "Regular Post Assignment"), ("temporary", "Temporary Detail"), ("reliever", "Reliever Pool Assignment"), ("acting_oic", "Acting Detachment Commander / OIC")], default="regular", max_length=20)),
                ("start_date", models.DateField(db_index=True)),
                ("end_date", models.DateField(blank=True, db_index=True, null=True)),
                ("approval_status", models.CharField(choices=[("pending", "Pending Approval"), ("approved", "Approved / Active"), ("rejected", "Rejected"), ("ended", "Ended"), ("cancelled", "Cancelled")], db_index=True, default="pending", max_length=20)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("reason", models.CharField(blank=True, default="", max_length=255)),
                ("notes", models.TextField(blank=True, default="")),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_guard_assignments", to=settings.AUTH_USER_MODEL)),
                ("assigned_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_guard_assignments", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assignments", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("security_post", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="guard_assignments", to="ragnar_org.securitypost")),
            ],
            options={
                "verbose_name": "Guard Assignment",
                "verbose_name_plural": "Guard Assignments",
                "ordering": ["-start_date", "-id"],
            },
        ),
        migrations.CreateModel(
            name="DutySchedule",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("duty_date", models.DateField(db_index=True)),
                ("start_time", models.TimeField()),
                ("end_time", models.TimeField()),
                ("start_datetime", models.DateTimeField(db_index=True)),
                ("end_datetime", models.DateTimeField(db_index=True)),
                ("is_rest_day", models.BooleanField(default=False)),
                ("holiday_type", models.CharField(choices=[("none", "Regular Day"), ("regular", "Regular Holiday"), ("special_non_working", "Special Non-Working Holiday"), ("special_working", "Special Working Day"), ("double_holiday", "Double Holiday")], default="none", max_length=24)),
                ("is_overtime_authorized", models.BooleanField(default=False)),
                ("schedule_status", models.CharField(choices=[("scheduled", "Scheduled"), ("confirmed", "Confirmed"), ("relieved", "Relieved"), ("completed", "Completed"), ("absent", "Absent / No-Show"), ("cancelled", "Cancelled")], db_index=True, default="scheduled", max_length=20)),
                ("notes", models.TextField(blank=True, default="")),
                ("assignment", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="duty_schedules", to="ragnar_deployments.guardassignment")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="duty_schedules", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("roster_entry", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ragnar_duty_schedule", to="base.roster")),
                ("security_post", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="duty_schedules", to="ragnar_org.securitypost")),
                ("shift", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ragnar_duty_schedules", to="base.employeeshift")),
            ],
            options={
                "verbose_name": "Duty Schedule",
                "verbose_name_plural": "Duty Schedules",
                "ordering": ["start_datetime"],
            },
        ),
        migrations.CreateModel(
            name="DeploymentHistory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("action", models.CharField(choices=[("assigned", "Assigned"), ("approved", "Approved"), ("transferred", "Transferred"), ("temporary_detail", "Temporary Detail"), ("reliever_cover", "Reliever Cover"), ("ended", "Ended"), ("cancelled", "Cancelled")], db_index=True, max_length=24)),
                ("effective_date", models.DateField(default=django.utils.timezone.localdate)),
                ("end_date", models.DateField(blank=True, null=True)),
                ("notes", models.TextField(blank=True, default="")),
                ("assignment", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="history_logs", to="ragnar_deployments.guardassignment")),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="deployment_history", to="ragnar_org.branch")),
                ("client_site", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="deployment_history", to="ragnar_org.clientsite")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="deployment_history", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("recorded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="recorded_deployment_history", to=settings.AUTH_USER_MODEL)),
                ("security_post", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="deployment_history", to="ragnar_org.securitypost")),
            ],
            options={
                "verbose_name": "Deployment History",
                "verbose_name_plural": "Deployment Histories",
                "ordering": ["-effective_date", "-id"],
            },
        ),
        migrations.CreateModel(
            name="AttendanceReconciliation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("attendance_date", models.DateField(db_index=True)),
                ("source", models.CharField(choices=[("biometric", "Biometric Import"), ("geofence", "Geofence Mobile Punch"), ("manual", "Manual Entry"), ("supervisor_override", "Supervisor Override")], default="manual", max_length=24)),
                ("clock_in", models.DateTimeField(blank=True, null=True)),
                ("clock_out", models.DateTimeField(blank=True, null=True)),
                ("regular_minutes", models.PositiveIntegerField(default=0)),
                ("night_diff_minutes", models.PositiveIntegerField(default=0)),
                ("overtime_minutes", models.PositiveIntegerField(default=0)),
                ("night_diff_ot_minutes", models.PositiveIntegerField(default=0)),
                ("late_minutes", models.PositiveIntegerField(default=0)),
                ("undertime_minutes", models.PositiveIntegerField(default=0)),
                ("rest_day_minutes", models.PositiveIntegerField(default=0)),
                ("regular_holiday_minutes", models.PositiveIntegerField(default=0)),
                ("special_holiday_minutes", models.PositiveIntegerField(default=0)),
                ("overtime_approved", models.BooleanField(default=False)),
                ("reconciled_status", models.CharField(choices=[("pending", "Pending Reconciliation"), ("reconciled", "Reconciled"), ("exception", "Exception"), ("disputed", "Disputed")], db_index=True, default="pending", max_length=20)),
                ("exception_notes", models.TextField(blank=True, default="")),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_attendance_reconciliations", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("duty_schedule", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="attendance_reconciliation", to="ragnar_deployments.dutyschedule")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="attendance_reconciliations", to="ragnar_guards.guardprofile")),
                ("horilla_attendance", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ragnar_reconciliation", to="attendance.attendance")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
            ],
            options={
                "verbose_name": "Attendance Reconciliation",
                "verbose_name_plural": "Attendance Reconciliations",
                "ordering": ["-attendance_date", "-id"],
            },
        ),
        migrations.CreateModel(
            name="ReliefAssignment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("duty_date", models.DateField(db_index=True)),
                ("start_datetime", models.DateTimeField()),
                ("end_datetime", models.DateTimeField()),
                ("relief_reason", models.CharField(choices=[("sick_leave", "Sick Leave"), ("emergency", "Emergency Absence"), ("awol", "AWOL / No-Show"), ("reassignment", "Operational Reassignment"), ("other", "Other")], max_length=24)),
                ("approval_status", models.CharField(choices=[("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")], db_index=True, default="pending", max_length=20)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("notes", models.TextField(blank=True, default="")),
                ("absent_schedule", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="relief_assignments", to="ragnar_deployments.dutyschedule")),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_relief_assignments", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("original_guard", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="relieved_from_duties", to="ragnar_guards.guardprofile")),
                ("reliever_guard", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="relief_duties", to="ragnar_guards.guardprofile")),
                ("resulting_schedule", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="source_relief", to="ragnar_deployments.dutyschedule")),
                ("security_post", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="relief_assignments", to="ragnar_org.securitypost")),
            ],
            options={
                "verbose_name": "Relief Assignment",
                "verbose_name_plural": "Relief Assignments",
                "ordering": ["-duty_date", "-id"],
            },
        ),
        migrations.AddIndex(
            model_name="guardassignment",
            index=models.Index(fields=["guard_profile", "approval_status", "start_date"], name="ragnar_assign_grd_st_idx"),
        ),
        migrations.AddIndex(
            model_name="guardassignment",
            index=models.Index(fields=["security_post", "approval_status"], name="ragnar_assign_post_st_idx"),
        ),
        migrations.AddIndex(
            model_name="dutyschedule",
            index=models.Index(fields=["guard_profile", "start_datetime", "end_datetime"], name="ragnar_sched_grd_win_idx"),
        ),
        migrations.AddIndex(
            model_name="dutyschedule",
            index=models.Index(fields=["security_post", "duty_date"], name="ragnar_sched_post_dt_idx"),
        ),
        migrations.AddIndex(
            model_name="attendancereconciliation",
            index=models.Index(fields=["guard_profile", "attendance_date", "reconciled_status"], name="ragnar_attrec_grd_dt_idx"),
        ),
    ]
