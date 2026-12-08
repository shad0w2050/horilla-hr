# Generated manually for Ragnar Security Workforce Management System (Phase 2)

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("horilla_documents", "0003_alter_document_is_active_and_more"),
        ("ragnar_guards", "0001_initial"),
        ("ragnar_org", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="BackgroundCheck",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("check_type", models.CharField(choices=[("nbi", "NBI Clearance"), ("police", "Police Clearance"), ("barangay", "Barangay Clearance"), ("drug_test", "Drug Test"), ("neuro_psych", "Neuro-Psychiatric Evaluation"), ("employment_ref", "Employment Reference Check"), ("other", "Other Verification")], db_index=True, max_length=24)),
                ("reference_number", models.CharField(blank=True, default="", max_length=80)),
                ("issued_date", models.DateField(blank=True, null=True)),
                ("expiry_date", models.DateField(blank=True, db_index=True, null=True)),
                ("result", models.CharField(choices=[("pending", "Pending"), ("clear", "Clear / Passed"), ("flagged", "Flagged for Review"), ("failed", "Failed")], db_index=True, default="pending", max_length=20)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("notes", models.TextField(blank=True, default="")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("document", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="background_checks", to="horilla_documents.document")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="background_checks", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("verified_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="verified_background_checks", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Background Check",
                "verbose_name_plural": "Background Checks",
                "ordering": ["-issued_date", "-id"],
            },
        ),
        migrations.CreateModel(
            name="ComplianceAlert",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("alert_type", models.CharField(choices=[("lesp_expiring", "LESP Expiring Soon"), ("lesp_expired", "LESP Expired"), ("clearance_expiring", "Clearance Expiring Soon"), ("clearance_expired", "Clearance Expired"), ("training_expired", "Training / Certification Expired")], db_index=True, max_length=32)),
                ("severity", models.CharField(choices=[("info", "Info"), ("warning", "Warning"), ("critical", "Critical")], default="warning", max_length=16)),
                ("reference_model", models.CharField(blank=True, default="", max_length=64)),
                ("reference_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("due_date", models.DateField(blank=True, null=True)),
                ("message", models.TextField()),
                ("is_resolved", models.BooleanField(db_index=True, default=False)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="compliance_alerts", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("resolved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="resolved_compliance_alerts", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Compliance Alert",
                "verbose_name_plural": "Compliance Alerts",
                "ordering": ["is_resolved", "-created_at"],
            },
        ),
        migrations.CreateModel(
            name="EligibilityAssessment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("effective_date", models.DateField(default=django.utils.timezone.localdate)),
                ("is_eligible", models.BooleanField(db_index=True, default=False)),
                ("blocking_reasons", models.JSONField(blank=True, default=list)),
                ("warnings", models.JSONField(blank=True, default=list)),
                ("assessed_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("assessed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="performed_eligibility_assessments", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="eligibility_assessments", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("target_post", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="eligibility_assessments", to="ragnar_org.securitypost")),
            ],
            options={
                "verbose_name": "Eligibility Assessment",
                "verbose_name_plural": "Eligibility Assessments",
                "ordering": ["-assessed_at", "-id"],
            },
        ),
        migrations.CreateModel(
            name="SecurityLicense",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("license_number", models.CharField(max_length=64, unique=True)),
                ("license_category", models.CharField(choices=[("sg", "Security Guard (SG)"), ("lg", "Lady Guard (LG)"), ("so", "Security Officer (SO)"), ("sc", "Security Consultant (SC)"), ("cs", "Certified Security Specialist (CS)"), ("pi", "Private Investigator (PI)")], default="sg", max_length=16)),
                ("issuing_authority", models.CharField(default="PNP-SOSIA", max_length=120)),
                ("issued_date", models.DateField()),
                ("expiry_date", models.DateField(db_index=True)),
                ("firearm_permit_no", models.CharField(blank=True, default="", max_length=64)),
                ("firearm_permit_expiry", models.DateField(blank=True, null=True)),
                ("verification_status", models.CharField(choices=[("pending", "Pending Verification"), ("verified", "Verified"), ("rejected", "Rejected"), ("revoked", "Revoked / Suspended")], db_index=True, default="pending", max_length=20)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("notify_days_before", models.PositiveSmallIntegerField(default=60)),
                ("notes", models.TextField(blank=True, default="")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("document", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="security_licenses", to="horilla_documents.document")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="licenses", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("verified_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="verified_security_licenses", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Security License (LESP)",
                "verbose_name_plural": "Security Licenses (LESP)",
                "ordering": ["-expiry_date"],
            },
        ),
        migrations.CreateModel(
            name="TrainingRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("training_type", models.CharField(choices=[("plsc", "Pre-Licensing Security Course (PLSC)"), ("retraining", "Mandatory Retraining / Refresher"), ("firearms_proficiency", "Firearms Proficiency"), ("first_aid_bls", "First Aid / BLS"), ("fire_safety", "Fire Safety & Emergency Response"), ("vip_protection", "VIP / Executive Protection"), ("other", "Other Certification")], max_length=32)),
                ("course_name", models.CharField(max_length=180)),
                ("provider", models.CharField(blank=True, default="", max_length=150)),
                ("certificate_number", models.CharField(blank=True, default="", max_length=80)),
                ("completed_date", models.DateField()),
                ("expiry_date", models.DateField(blank=True, db_index=True, null=True)),
                ("hours_completed", models.DecimalField(decimal_places=2, default=0, max_digits=6)),
                ("passed", models.BooleanField(default=True)),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("document", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="training_records", to="horilla_documents.document")),
                ("guard_profile", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="training_records", to="ragnar_guards.guardprofile")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
            ],
            options={
                "verbose_name": "Training Record",
                "verbose_name_plural": "Training Records",
                "ordering": ["-completed_date"],
            },
        ),
        migrations.AddIndex(
            model_name="securitylicense",
            index=models.Index(fields=["guard_profile", "verification_status", "expiry_date"], name="ragnar_lic_grd_st_exp_idx"),
        ),
    ]
