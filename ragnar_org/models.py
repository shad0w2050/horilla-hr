"""Organization, Branch, Client Account, Client Site, and Security Post models."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from base.horilla_company_manager import HorillaCompanyManager
from base.models import Company
from employee.models import Employee
from horilla.models import HorillaModel

code_validator = RegexValidator(
    regex=r"^[A-Z0-9][A-Z0-9\-_]{1,31}$",
    message=_("Code must be 2-32 uppercase alphanumeric characters, hyphens, or underscores."),
)


class Branch(HorillaModel):
    """Organizational operating branch under the legal Company entity."""

    STATUS_ACTIVE = "active"
    STATUS_INACTIVE = "inactive"
    STATUS_SUSPENDED = "suspended"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, _("Active")),
        (STATUS_INACTIVE, _("Inactive")),
        (STATUS_SUSPENDED, _("Suspended")),
    ]

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="ragnar_branches",
        verbose_name=_("Company"),
    )
    code = models.CharField(
        max_length=32,
        validators=[code_validator],
        verbose_name=_("Branch Code"),
    )
    name = models.CharField(max_length=120, verbose_name=_("Branch Name"))
    dole_region_code = models.CharField(
        max_length=32,
        blank=True,
        default="",
        verbose_name=_("DOLE Wage Region Code"),
        help_text=_("Configurable DOLE region identifier (e.g., NCR, R-III, R-IV-A) used for wage order rules."),
    )
    address = models.TextField(max_length=500, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    province = models.CharField(max_length=100, blank=True, default="")
    region = models.CharField(max_length=100, blank=True, default="")
    postal_code = models.CharField(max_length=20, blank=True, default="")
    contact_email = models.EmailField(blank=True, default="")
    contact_phone = models.CharField(max_length=30, blank=True, default="")
    timezone_name = models.CharField(max_length=64, default="Asia/Manila")
    branch_manager = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_ragnar_branches",
        verbose_name=_("Branch Manager"),
    )
    is_head_office = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        db_index=True,
    )

    objects = HorillaCompanyManager(related_company_field="company")

    class Meta:
        verbose_name = _("Branch")
        verbose_name_plural = _("Branches")
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="ragnar_org_branch_company_code_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "status"], name="ragnar_branch_co_stat_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"

    def clean(self):
        super().clean()
        if self.code:
            self.code = self.code.strip().upper()
        if self.branch_manager_id and hasattr(self.branch_manager, "employee_work_info"):
            work_info = getattr(self.branch_manager, "employee_work_info", None)
            if work_info and work_info.company_id and self.company_id:
                if work_info.company_id != self.company_id:
                    raise ValidationError(
                        {"branch_manager": _("Branch manager must belong to the same company.")}
                    )


class UserBranchScope(HorillaModel):
    """Explicit branch-level RBAC assignment for HR, Operations, Finance, and Management."""

    ROLE_HR = "hr"
    ROLE_OPERATIONS = "operations"
    ROLE_FINANCE = "finance"
    ROLE_MANAGEMENT = "management"
    ROLE_CHOICES = [
        (ROLE_HR, _("HR Administration")),
        (ROLE_OPERATIONS, _("Operations Management")),
        (ROLE_FINANCE, _("Finance & Payroll")),
        (ROLE_MANAGEMENT, _("Executive Management")),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ragnar_branch_scopes",
        verbose_name=_("User"),
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        related_name="user_scopes",
        verbose_name=_("Branch"),
    )
    role_scope = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        db_index=True,
        verbose_name=_("Functional Role Scope"),
    )
    can_manage_all_sites = models.BooleanField(
        default=True,
        help_text=_("If false, user operational access is further restricted via UserSiteScope."),
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="granted_branch_scopes",
        editable=False,
    )

    objects = HorillaCompanyManager(related_company_field="branch__company")

    class Meta:
        verbose_name = _("User Branch Scope")
        verbose_name_plural = _("User Branch Scopes")
        constraints = [
            models.UniqueConstraint(
                fields=["user", "branch", "role_scope"],
                name="ragnar_org_user_branch_role_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "is_active"], name="ragnar_ubs_user_act_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.user} -> {self.branch.code} ({self.role_scope})"


class ClientAccount(HorillaModel):
    """Client organization serviced by Ragnar Security Group. Never exposes HR PII."""

    STATUS_PROSPECT = "prospect"
    STATUS_ACTIVE = "active"
    STATUS_ON_HOLD = "on_hold"
    STATUS_TERMINATED = "terminated"
    STATUS_CHOICES = [
        (STATUS_PROSPECT, _("Prospect")),
        (STATUS_ACTIVE, _("Active")),
        (STATUS_ON_HOLD, _("On Hold")),
        (STATUS_TERMINATED, _("Terminated")),
    ]

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="ragnar_clients",
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="client_accounts",
        verbose_name=_("Managing Branch"),
    )
    client_code = models.CharField(
        max_length=32,
        validators=[code_validator],
        verbose_name=_("Client Code"),
    )
    name = models.CharField(max_length=180, verbose_name=_("Client Name"))
    industry = models.CharField(max_length=100, blank=True, default="")
    billing_address = models.TextField(max_length=500, blank=True, default="")
    primary_contact_name = models.CharField(max_length=120, blank=True, default="")
    primary_contact_email = models.EmailField(blank=True, default="")
    primary_contact_phone = models.CharField(max_length=30, blank=True, default="")
    contract_start_date = models.DateField(null=True, blank=True)
    contract_end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        db_index=True,
    )
    service_notes = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="company")

    class Meta:
        verbose_name = _("Client Account")
        verbose_name_plural = _("Client Accounts")
        ordering = ["client_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "client_code"],
                name="ragnar_org_client_company_code_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["branch", "status"], name="ragnar_client_br_stat_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.client_code} - {self.name}"

    def clean(self):
        super().clean()
        if self.client_code:
            self.client_code = self.client_code.strip().upper()
        if self.branch_id and self.company_id and self.branch.company_id != self.company_id:
            raise ValidationError({"branch": _("Branch must belong to the same company.")})
        if (
            self.contract_start_date
            and self.contract_end_date
            and self.contract_end_date < self.contract_start_date
        ):
            raise ValidationError(
                {"contract_end_date": _("Contract end date cannot precede start date.")}
            )


class ClientSite(HorillaModel):
    """Physical client site under a ClientAccount and operational Branch."""

    RISK_LOW = "low"
    RISK_STANDARD = "standard"
    RISK_HIGH = "high"
    RISK_CRITICAL = "critical"
    RISK_CHOICES = [
        (RISK_LOW, _("Low")),
        (RISK_STANDARD, _("Standard")),
        (RISK_HIGH, _("High")),
        (RISK_CRITICAL, _("Critical")),
    ]

    STATUS_ACTIVE = "active"
    STATUS_MOBILIZING = "mobilizing"
    STATUS_SUSPENDED = "suspended"
    STATUS_CLOSED = "closed"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, _("Active")),
        (STATUS_MOBILIZING, _("Mobilizing")),
        (STATUS_SUSPENDED, _("Suspended")),
        (STATUS_CLOSED, _("Closed")),
    ]

    client_account = models.ForeignKey(
        ClientAccount,
        on_delete=models.PROTECT,
        related_name="sites",
        verbose_name=_("Client Account"),
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="client_sites",
        verbose_name=_("Operating Branch"),
    )
    site_code = models.CharField(
        max_length=32,
        validators=[code_validator],
        verbose_name=_("Site Code"),
    )
    name = models.CharField(max_length=180, verbose_name=_("Site Name"))
    address = models.TextField(max_length=500, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    province = models.CharField(max_length=100, blank=True, default="")
    dole_region_code = models.CharField(
        max_length=32,
        blank=True,
        default="",
        verbose_name=_("Site DOLE Wage Region Override"),
    )
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    geofence_radius_meters = models.PositiveIntegerField(default=150)
    risk_level = models.CharField(
        max_length=20, choices=RISK_CHOICES, default=RISK_STANDARD
    )
    site_supervisor = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supervised_ragnar_sites",
        verbose_name=_("Site Supervisor"),
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        db_index=True,
    )

    objects = HorillaCompanyManager(related_company_field="branch__company")

    class Meta:
        verbose_name = _("Client Site")
        verbose_name_plural = _("Client Sites")
        ordering = ["site_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["client_account", "site_code"],
                name="ragnar_org_site_client_code_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["branch", "status"], name="ragnar_site_br_stat_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.site_code} - {self.name}"

    def clean(self):
        super().clean()
        if self.site_code:
            self.site_code = self.site_code.strip().upper()
        if (
            self.client_account_id
            and self.branch_id
            and self.client_account.company_id != self.branch.company_id
        ):
            raise ValidationError(
                {"branch": _("Site branch must belong to the same company as the client account.")}
            )


class SecurityPost(HorillaModel):
    """Specific guard post/station within a ClientSite."""

    POST_GATE = "gate"
    POST_ROVING = "roving"
    POST_CONTROL_ROOM = "control_room"
    POST_LOBBY = "lobby"
    POST_VIP = "vip"
    POST_ARMORY = "armory"
    POST_PERIMETER = "perimeter"
    POST_OTHER = "other"
    POST_TYPE_CHOICES = [
        (POST_GATE, _("Main / Vehicle Gate")),
        (POST_ROVING, _("Roving Patrol")),
        (POST_CONTROL_ROOM, _("CCTV / Control Room")),
        (POST_LOBBY, _("Lobby / Reception")),
        (POST_VIP, _("Executive / VIP Protection")),
        (POST_ARMORY, _("Armory / Vault")),
        (POST_PERIMETER, _("Perimeter Post")),
        (POST_OTHER, _("Other")),
    ]

    STATUS_ACTIVE = "active"
    STATUS_INACTIVE = "inactive"
    STATUS_DECOMMISSIONED = "decommissioned"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, _("Active")),
        (STATUS_INACTIVE, _("Inactive")),
        (STATUS_DECOMMISSIONED, _("Decommissioned")),
    ]

    client_site = models.ForeignKey(
        ClientSite,
        on_delete=models.PROTECT,
        related_name="security_posts",
        verbose_name=_("Client Site"),
    )
    post_code = models.CharField(
        max_length=32,
        validators=[code_validator],
        verbose_name=_("Post Code"),
    )
    name = models.CharField(max_length=150, verbose_name=_("Post Name"))
    post_type = models.CharField(
        max_length=24, choices=POST_TYPE_CHOICES, default=POST_GATE
    )
    is_armed = models.BooleanField(default=False, verbose_name=_("Armed Post"))
    required_headcount_per_shift = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name=_("Required Guards Per Shift"),
    )
    minimum_rank_order = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name=_("Minimum Rank Level"),
    )
    shift_pattern_notes = models.CharField(max_length=255, blank=True, default="")
    special_instructions = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        db_index=True,
    )

    objects = HorillaCompanyManager(related_company_field="client_site__branch__company")

    class Meta:
        verbose_name = _("Security Post")
        verbose_name_plural = _("Security Posts")
        ordering = ["post_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["client_site", "post_code"],
                name="ragnar_org_post_site_code_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["client_site", "status"], name="ragnar_post_site_stat_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.client_site.site_code}/{self.post_code} - {self.name}"

    def clean(self):
        super().clean()
        if self.post_code:
            self.post_code = self.post_code.strip().upper()


class UserSiteScope(HorillaModel):
    """Fine-grained site-level operational access for field supervisors/operations."""

    ACCESS_VIEW = "view"
    ACCESS_OPERATE = "operate"
    ACCESS_APPROVE = "approve"
    ACCESS_CHOICES = [
        (ACCESS_VIEW, _("Read Only")),
        (ACCESS_OPERATE, _("Operational Scheduling")),
        (ACCESS_APPROVE, _("Supervisor Approval")),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ragnar_site_scopes",
    )
    client_site = models.ForeignKey(
        ClientSite,
        on_delete=models.CASCADE,
        related_name="user_scopes",
    )
    access_level = models.CharField(
        max_length=20, choices=ACCESS_CHOICES, default=ACCESS_OPERATE
    )

    objects = HorillaCompanyManager(related_company_field="client_site__branch__company")

    class Meta:
        verbose_name = _("User Site Scope")
        verbose_name_plural = _("User Site Scopes")
        constraints = [
            models.UniqueConstraint(
                fields=["user", "client_site"],
                name="ragnar_org_user_site_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} -> {self.client_site.site_code} ({self.access_level})"
