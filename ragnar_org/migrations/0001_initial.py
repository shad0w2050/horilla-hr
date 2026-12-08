# Generated manually for Ragnar Security Workforce Management System (Phase 1)

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("base", "0025_forcepasswordchangesetting"),
        ("employee", "0012_employee_email_optional"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Branch",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("code", models.CharField(max_length=32, validators=[django.core.validators.RegexValidator(message="Code must be 2-32 uppercase alphanumeric characters, hyphens, or underscores.", regex="^[A-Z0-9][A-Z0-9\\-_]{1,31}$")], verbose_name="Branch Code")),
                ("name", models.CharField(max_length=120, verbose_name="Branch Name")),
                ("dole_region_code", models.CharField(blank=True, default="", help_text="Configurable DOLE region identifier (e.g., NCR, R-III, R-IV-A) used for wage order rules.", max_length=32, verbose_name="DOLE Wage Region Code")),
                ("address", models.TextField(blank=True, default="", max_length=500)),
                ("city", models.CharField(blank=True, default="", max_length=100)),
                ("province", models.CharField(blank=True, default="", max_length=100)),
                ("region", models.CharField(blank=True, default="", max_length=100)),
                ("postal_code", models.CharField(blank=True, default="", max_length=20)),
                ("contact_email", models.EmailField(blank=True, default="", max_length=254)),
                ("contact_phone", models.CharField(blank=True, default="", max_length=30)),
                ("timezone_name", models.CharField(default="Asia/Manila", max_length=64)),
                ("is_head_office", models.BooleanField(default=False)),
                ("status", models.CharField(choices=[("active", "Active"), ("inactive", "Inactive"), ("suspended", "Suspended")], db_index=True, default="active", max_length=20)),
                ("branch_manager", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="managed_ragnar_branches", to="employee.employee", verbose_name="Branch Manager")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="ragnar_branches", to="base.company", verbose_name="Company")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
            ],
            options={
                "verbose_name": "Branch",
                "verbose_name_plural": "Branches",
                "ordering": ["code"],
            },
        ),
        migrations.CreateModel(
            name="ClientAccount",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("client_code", models.CharField(max_length=32, validators=[django.core.validators.RegexValidator(message="Code must be 2-32 uppercase alphanumeric characters, hyphens, or underscores.", regex="^[A-Z0-9][A-Z0-9\\-_]{1,31}$")], verbose_name="Client Code")),
                ("name", models.CharField(max_length=180, verbose_name="Client Name")),
                ("industry", models.CharField(blank=True, default="", max_length=100)),
                ("billing_address", models.TextField(blank=True, default="", max_length=500)),
                ("primary_contact_name", models.CharField(blank=True, default="", max_length=120)),
                ("primary_contact_email", models.EmailField(blank=True, default="", max_length=254)),
                ("primary_contact_phone", models.CharField(blank=True, default="", max_length=30)),
                ("contract_start_date", models.DateField(blank=True, null=True)),
                ("contract_end_date", models.DateField(blank=True, null=True)),
                ("status", models.CharField(choices=[("prospect", "Prospect"), ("active", "Active"), ("on_hold", "On Hold"), ("terminated", "Terminated")], db_index=True, default="active", max_length=20)),
                ("service_notes", models.TextField(blank=True, default="")),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="client_accounts", to="ragnar_org.branch", verbose_name="Managing Branch")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="ragnar_clients", to="base.company")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
            ],
            options={
                "verbose_name": "Client Account",
                "verbose_name_plural": "Client Accounts",
                "ordering": ["client_code"],
            },
        ),
        migrations.CreateModel(
            name="ClientSite",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("site_code", models.CharField(max_length=32, validators=[django.core.validators.RegexValidator(message="Code must be 2-32 uppercase alphanumeric characters, hyphens, or underscores.", regex="^[A-Z0-9][A-Z0-9\\-_]{1,31}$")], verbose_name="Site Code")),
                ("name", models.CharField(max_length=180, verbose_name="Site Name")),
                ("address", models.TextField(blank=True, default="", max_length=500)),
                ("city", models.CharField(blank=True, default="", max_length=100)),
                ("province", models.CharField(blank=True, default="", max_length=100)),
                ("dole_region_code", models.CharField(blank=True, default="", max_length=32, verbose_name="Site DOLE Wage Region Override")),
                ("latitude", models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True)),
                ("longitude", models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True)),
                ("geofence_radius_meters", models.PositiveIntegerField(default=150)),
                ("risk_level", models.CharField(choices=[("low", "Low"), ("standard", "Standard"), ("high", "High"), ("critical", "Critical")], default="standard", max_length=20)),
                ("status", models.CharField(choices=[("active", "Active"), ("mobilizing", "Mobilizing"), ("suspended", "Suspended"), ("closed", "Closed")], db_index=True, default="active", max_length=20)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="client_sites", to="ragnar_org.branch", verbose_name="Operating Branch")),
                ("client_account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="sites", to="ragnar_org.clientaccount", verbose_name="Client Account")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("site_supervisor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="supervised_ragnar_sites", to="employee.employee", verbose_name="Site Supervisor")),
            ],
            options={
                "verbose_name": "Client Site",
                "verbose_name_plural": "Client Sites",
                "ordering": ["site_code"],
            },
        ),
        migrations.CreateModel(
            name="SecurityPost",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("post_code", models.CharField(max_length=32, validators=[django.core.validators.RegexValidator(message="Code must be 2-32 uppercase alphanumeric characters, hyphens, or underscores.", regex="^[A-Z0-9][A-Z0-9\\-_]{1,31}$")], verbose_name="Post Code")),
                ("name", models.CharField(max_length=150, verbose_name="Post Name")),
                ("post_type", models.CharField(choices=[("gate", "Main / Vehicle Gate"), ("roving", "Roving Patrol"), ("control_room", "CCTV / Control Room"), ("lobby", "Lobby / Reception"), ("vip", "Executive / VIP Protection"), ("armory", "Armory / Vault"), ("perimeter", "Perimeter Post"), ("other", "Other")], default="gate", max_length=24)),
                ("is_armed", models.BooleanField(default=False, verbose_name="Armed Post")),
                ("required_headcount_per_shift", models.PositiveSmallIntegerField(default=1, validators=[django.core.validators.MinValueValidator(1)], verbose_name="Required Guards Per Shift")),
                ("minimum_rank_order", models.PositiveSmallIntegerField(default=1, validators=[django.core.validators.MinValueValidator(1)], verbose_name="Minimum Rank Level")),
                ("shift_pattern_notes", models.CharField(blank=True, default="", max_length=255)),
                ("special_instructions", models.TextField(blank=True, default="")),
                ("status", models.CharField(choices=[("active", "Active"), ("inactive", "Inactive"), ("decommissioned", "Decommissioned")], db_index=True, default="active", max_length=20)),
                ("client_site", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="security_posts", to="ragnar_org.clientsite", verbose_name="Client Site")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
            ],
            options={
                "verbose_name": "Security Post",
                "verbose_name_plural": "Security Posts",
                "ordering": ["post_code"],
            },
        ),
        migrations.CreateModel(
            name="UserBranchScope",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("role_scope", models.CharField(choices=[("hr", "HR Administration"), ("operations", "Operations Management"), ("finance", "Finance & Payroll"), ("management", "Executive Management")], db_index=True, max_length=20, verbose_name="Functional Role Scope")),
                ("can_manage_all_sites", models.BooleanField(default=True, help_text="If false, user operational access is further restricted via UserSiteScope.")),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="user_scopes", to="ragnar_org.branch", verbose_name="Branch")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("granted_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="granted_branch_scopes", to=settings.AUTH_USER_MODEL)),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ragnar_branch_scopes", to=settings.AUTH_USER_MODEL, verbose_name="User")),
            ],
            options={
                "verbose_name": "User Branch Scope",
                "verbose_name_plural": "User Branch Scopes",
            },
        ),
        migrations.CreateModel(
            name="UserSiteScope",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, verbose_name="Created At")),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                ("access_level", models.CharField(choices=[("view", "Read Only"), ("operate", "Operational Scheduling"), ("approve", "Supervisor Approval")], default="operate", max_length=20)),
                ("client_site", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="user_scopes", to="ragnar_org.clientsite")),
                ("created_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name="Created By")),
                ("modified_by", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_modified_by", to=settings.AUTH_USER_MODEL, verbose_name="Modified By")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ragnar_site_scopes", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "User Site Scope",
                "verbose_name_plural": "User Site Scopes",
            },
        ),
        migrations.AddConstraint(
            model_name="branch",
            constraint=models.UniqueConstraint(fields=("company", "code"), name="ragnar_org_branch_company_code_uniq"),
        ),
        migrations.AddIndex(
            model_name="branch",
            index=models.Index(fields=["company", "status"], name="ragnar_branch_co_stat_idx"),
        ),
        migrations.AddConstraint(
            model_name="clientaccount",
            constraint=models.UniqueConstraint(fields=("company", "client_code"), name="ragnar_org_client_company_code_uniq"),
        ),
        migrations.AddIndex(
            model_name="clientaccount",
            index=models.Index(fields=["branch", "status"], name="ragnar_client_br_stat_idx"),
        ),
        migrations.AddConstraint(
            model_name="clientsite",
            constraint=models.UniqueConstraint(fields=("client_account", "site_code"), name="ragnar_org_site_client_code_uniq"),
        ),
        migrations.AddIndex(
            model_name="clientsite",
            index=models.Index(fields=["branch", "status"], name="ragnar_site_br_stat_idx"),
        ),
        migrations.AddConstraint(
            model_name="securitypost",
            constraint=models.UniqueConstraint(fields=("client_site", "post_code"), name="ragnar_org_post_site_code_uniq"),
        ),
        migrations.AddIndex(
            model_name="securitypost",
            index=models.Index(fields=["client_site", "status"], name="ragnar_post_site_stat_idx"),
        ),
        migrations.AddConstraint(
            model_name="userbranchscope",
            constraint=models.UniqueConstraint(fields=("user", "branch", "role_scope"), name="ragnar_org_user_branch_role_uniq"),
        ),
        migrations.AddIndex(
            model_name="userbranchscope",
            index=models.Index(fields=["user", "is_active"], name="ragnar_ubs_user_act_idx"),
        ),
        migrations.AddConstraint(
            model_name="usersitescope",
            constraint=models.UniqueConstraint(fields=("user", "client_site"), name="ragnar_org_user_site_uniq"),
        ),
    ]
