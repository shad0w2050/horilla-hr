# Generated manually for Ragnar Security Workforce Management System (Phase 1)

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("base", "0025_forcepasswordchangesetting"),
        ("employee", "0012_employee_email_optional"),
        ("horilla_documents", "0003_alter_document_is_active_and_more"),
        ("ragnar_org", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SecurityRank",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("code", models.CharField(max_length=16, validators=[django.core.validators.RegexValidator(message="Code must be 2-32 uppercase alphanumeric characters, hyphens, or underscores.", regex="^[A-Z0-9][A-Z0-9\\-_]{1,31}$")], verbose_name="Rank Code")),
                ("name", models.CharField(max_length=100, verbose_name="Rank Name")),
                ("rank_order", models.PositiveSmallIntegerField(default=1, help_text="Higher values represent higher command/post eligibility ranks.", validators=[django.core.validators.MinValueValidator(1)], verbose_name="Hierarchy Level")),
                ("requires_lesp", models.BooleanField(default=True, verbose_name="Requires Valid LESP")),
                ("is_supervisory", models.BooleanField(default=False)),
                ("description", models.TextField(blank=True, default="")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="ragnar_security_ranks", to="base.company")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
            ],
            options={
                "verbose_name": "Security Rank",
                "verbose_name_plural": "Security Ranks",
                "ordering": ["rank_order", "code"],
            },
        ),
        migrations.CreateModel(
            name="GuardProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("personnel_number", models.CharField(blank=True, max_length=40, unique=True, verbose_name="Agency Personnel Number")),
                ("employment_status", models.CharField(choices=[("applicant", "Applicant / Pre-Deployment"), ("probationary", "Probationary"), ("regular", "Regular"), ("reliever_pool", "Reliever Pool"), ("suspended", "Suspended"), ("on_leave", "On Leave"), ("awol", "AWOL"), ("resigned", "Resigned"), ("terminated", "Terminated"), ("retired", "Retired")], db_index=True, default="probationary", max_length=24)),
                ("hire_date", models.DateField(blank=True, null=True)),
                ("regularization_date", models.DateField(blank=True, null=True)),
                ("separation_date", models.DateField(blank=True, null=True)),
                ("separation_reason", models.CharField(blank=True, default="", max_length=255)),
                ("firearm_authorized", models.BooleanField(default=False)),
                ("driver_license_no", models.CharField(blank=True, default="", max_length=64)),
                ("height_cm", models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True)),
                ("blood_type", models.CharField(blank=True, default="", max_length=8)),
                ("notes", models.TextField(blank=True, default="")),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="guards", to="ragnar_org.branch", verbose_name="Home Branch")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("employee", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="guard_profile", to="employee.employee", verbose_name="Authoritative Employee Record")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("rank", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="guards", to="ragnar_guards.securityrank", verbose_name="Security Rank")),
            ],
            options={
                "verbose_name": "Guard Profile",
                "verbose_name_plural": "Guard Profiles",
                "ordering": ["personnel_number"],
            },
        ),
        migrations.CreateModel(
            name="PersonnelDocumentRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("category", models.CharField(choices=[("nbi_clearance", "NBI Clearance"), ("police_clearance", "Police Clearance"), ("barangay_clearance", "Barangay Clearance"), ("drug_test", "Drug Test"), ("neuro_psych", "Neuro-Psychiatric Evaluation"), ("medical_exam", "Medical / Physical Exam"), ("lesp_copy", "LESP License Copy"), ("training_cert", "Training Certificate"), ("gov_id", "Government ID"), ("other", "Other")], db_index=True, max_length=32)),
                ("document_number", models.CharField(blank=True, default="", max_length=80)),
                ("verification_status", models.CharField(choices=[("pending", "Pending Verification"), ("verified", "Verified"), ("rejected", "Rejected"), ("expired", "Expired")], db_index=True, default="pending", max_length=20)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("verification_notes", models.TextField(blank=True, default="")),
                ("is_confidential", models.BooleanField(default=True)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("document", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="ragnar_metadata", to="horilla_documents.document")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="document_records", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("verified_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="verified_ragnar_documents", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Personnel Document Record",
                "verbose_name_plural": "Personnel Document Records",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="PersonnelHistory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("event_type", models.CharField(choices=[("hired", "Hired / Registered"), ("rank_change", "Rank Change"), ("branch_transfer", "Branch Transfer"), ("status_change", "Employment Status Change"), ("separated", "Separated"), ("reinstated", "Reinstated"), ("note", "Administrative Note")], db_index=True, max_length=24)),
                ("previous_status", models.CharField(blank=True, default="", max_length=24)),
                ("new_status", models.CharField(blank=True, default="", max_length=24)),
                ("effective_date", models.DateField(default=django.utils.timezone.localdate)),
                ("reason", models.TextField(blank=True, default="")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="history_entries", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("new_branch", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="ragnar_org.branch")),
                ("new_rank", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="ragnar_guards.securityrank")),
                ("previous_branch", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="ragnar_org.branch")),
                ("previous_rank", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="ragnar_guards.securityrank")),
                ("recorded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="recorded_personnel_history", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Personnel History",
                "verbose_name_plural": "Personnel Histories",
                "ordering": ["-effective_date", "-id"],
            },
        ),
        migrations.CreateModel(
            name="PersonnelNumberSequence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("year", models.PositiveIntegerField()),
                ("last_sequence", models.PositiveIntegerField(default=0)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="personnel_sequences", to="ragnar_org.branch")),
            ],
            options={
                "verbose_name": "Personnel Number Sequence",
                "verbose_name_plural": "Personnel Number Sequences",
            },
        ),
        migrations.AddConstraint(
            model_name="securityrank",
            constraint=models.UniqueConstraint(fields=("company", "code"), name="ragnar_guards_rank_company_code_uniq"),
        ),
        migrations.AddIndex(
            model_name="guardprofile",
            index=models.Index(fields=["branch", "employment_status"], name="ragnar_guard_br_stat_idx"),
        ),
        migrations.AddIndex(
            model_name="personnelhistory",
            index=models.Index(fields=["guard_profile", "-effective_date"], name="ragnar_phist_guard_dt_idx"),
        ),
        migrations.AddConstraint(
            model_name="personnelnumbersequence",
            constraint=models.UniqueConstraint(fields=("branch", "year"), name="ragnar_guards_seq_branch_year_uniq"),
        ),
    ]
