# Generated manually for Ragnar Security Workforce Management System (Phase 5)

from decimal import Decimal
import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("employee", "0012_employee_email_optional"),
        ("ragnar_guards", "0001_initial"),
        ("ragnar_org", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AuditEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_category", models.CharField(choices=[("auth", "Authentication / MFA"), ("rbac", "RBAC & Scope Access"), ("compliance", "Compliance & Licensing"), ("deployment", "Deployments & Scheduling"), ("payroll", "Payroll & Financial"), ("discipline", "Discipline & Investigations"), ("privacy", "Document & Privacy Access"), ("integration", "External Integration Interface")], db_index=True, max_length=24)),
                ("action", models.CharField(db_index=True, max_length=100)),
                ("target_model", models.CharField(blank=True, default="", max_length=80)),
                ("target_id", models.CharField(blank=True, default="", max_length=64)),
                ("ip_address", models.GenericIPAddressField(blank=True, null=True)),
                ("metadata_json", models.JSONField(blank=True, default=dict)),
                ("occurred_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ragnar_audit_events", to=settings.AUTH_USER_MODEL)),
                ("branch", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="audit_events", to="ragnar_org.branch")),
            ],
            options={
                "verbose_name": "Audit Event",
                "verbose_name_plural": "Audit Events",
                "ordering": ["-occurred_at", "-id"],
            },
        ),
        migrations.CreateModel(
            name="DisciplinaryCase",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("case_number", models.CharField(max_length=40, unique=True)),
                ("incident_date", models.DateField(db_index=True)),
                ("category", models.CharField(choices=[("attendance_awol", "Attendance / AWOL"), ("post_abandonment", "Post Abandonment / Sleeping on Post"), ("uniform_grooming", "Uniform & Grooming"), ("insubordination", "Insubordination"), ("firearm_safety", "Firearm / Equipment Safety Violation"), ("client_complaint", "Client Service Complaint"), ("integrity", "Integrity / Misconduct"), ("other", "Other")], db_index=True, max_length=32)),
                ("severity", models.CharField(choices=[("minor", "Minor"), ("moderate", "Moderate"), ("major", "Major"), ("grave", "Grave")], default="minor", max_length=16)),
                ("status", models.CharField(choices=[("reported", "Reported"), ("under_investigation", "Under Investigation"), ("nte_issued", "Notice to Explain (NTE) Issued"), ("hearing_scheduled", "Administrative Hearing Scheduled"), ("resolved", "Resolved"), ("dismissed", "Dismissed")], db_index=True, default="reported", max_length=24)),
                ("summary", models.TextField()),
                ("investigation_findings", models.TextField(blank=True, default="")),
                ("corrective_action", models.CharField(blank=True, default="", max_length=255)),
                ("suspension_days", models.PositiveSmallIntegerField(default=0)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("client_site", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="disciplinary_cases", to="ragnar_org.clientsite")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="disciplinary_cases", to="ragnar_guards.guardprofile")),
                ("horilla_action", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ragnar_cases", to="employee.disciplinaryaction")),
                ("investigator", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="investigated_ragnar_cases", to=settings.AUTH_USER_MODEL)),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("resolved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="resolved_ragnar_cases", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Disciplinary Case",
                "verbose_name_plural": "Disciplinary Cases",
                "ordering": ["-incident_date", "-id"],
            },
        ),
        migrations.CreateModel(
            name="GuardEvaluation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("period_start", models.DateField()),
                ("period_end", models.DateField()),
                ("attendance_punctuality_score", models.DecimalField(decimal_places=2, max_digits=5, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)])),
                ("compliance_score", models.DecimalField(decimal_places=2, max_digits=5, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)])),
                ("post_discipline_score", models.DecimalField(decimal_places=2, max_digits=5, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)])),
                ("client_feedback_score", models.DecimalField(decimal_places=2, max_digits=5, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)])),
                ("overall_score", models.DecimalField(decimal_places=2, default=Decimal("0.00"), editable=False, max_digits=5)),
                ("kpi_metrics", models.JSONField(blank=True, default=dict)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("submitted", "Submitted"), ("acknowledged", "Acknowledged by Guard")], db_index=True, default="draft", max_length=20)),
                ("comments", models.TextField(blank=True, default="")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("evaluator", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="conducted_guard_evaluations", to="employee.employee")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="evaluations", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
            ],
            options={
                "verbose_name": "Guard Evaluation",
                "verbose_name_plural": "Guard Evaluations",
                "ordering": ["-period_end", "-id"],
            },
        ),
        migrations.CreateModel(
            name="PrivilegedMFADevice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("totp_secret", models.CharField(max_length=64)),
                ("is_verified", models.BooleanField(default=False)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("last_used_at", models.DateTimeField(blank=True, null=True)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="ragnar_mfa_device", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Privileged MFA Device",
                "verbose_name_plural": "Privileged MFA Devices",
            },
        ),
        migrations.AddIndex(
            model_name="auditevent",
            index=models.Index(fields=["event_category", "-occurred_at"], name="ragnar_audit_cat_dt_idx"),
        ),
    ]
