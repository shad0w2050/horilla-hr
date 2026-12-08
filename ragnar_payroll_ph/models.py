"""Philippine Payroll models with effective-dated configurable statutory tables & immutable finalization."""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import ProtectedError, Q
from django.utils.translation import gettext_lazy as _

from base.horilla_company_manager import HorillaCompanyManager
from base.models import Company
from horilla.models import HorillaModel
from payroll.models.models import Contract
from payroll.models.payroll_batch import PayrollBatch
from ragnar_guards.models import GuardProfile
from ragnar_org.models import Branch


class StatutoryConfiguration(HorillaModel):
    """Effective-dated, configurable statutory rate/bracket tables (zero hardcoded rates)."""

    TYPE_SSS = "sss"
    TYPE_PHILHEALTH = "philhealth"
    TYPE_PAGIBIG = "pagibig"
    TYPE_BIR = "bir_withholding"
    TYPE_DOLE_WAGE = "dole_wage_order"
    TYPE_DOLE_PREMIUMS = "dole_premiums"
    CONFIG_TYPE_CHOICES = [
        (TYPE_SSS, _("SSS Contribution Table")),
        (TYPE_PHILHEALTH, _("PhilHealth Contribution Rule")),
        (TYPE_PAGIBIG, _("Pag-IBIG (HDMF) Contribution Rule")),
        (TYPE_BIR, _("BIR Withholding Tax Table")),
        (TYPE_DOLE_WAGE, _("DOLE Regional Minimum Wage Order")),
        (TYPE_DOLE_PREMIUMS, _("DOLE Overtime / ND / Holiday Multipliers")),
    ]

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="ph_statutory_configs",
    )
    config_type = models.CharField(
        max_length=24, choices=CONFIG_TYPE_CHOICES, db_index=True
    )
    code = models.CharField(max_length=48)
    name = models.CharField(max_length=150)
    dole_region_code = models.CharField(
        max_length=32,
        blank=True,
        default="",
        help_text=_("Required for dole_wage_order; blank for nationwide statutory rules."),
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    rules_json = models.JSONField(
        help_text=_("Structured JSON brackets/rates/multipliers validated before production.")
    )
    reference_citation = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text=_("Circular / Wage Order / Republic Act citation."),
    )
    approved_for_production = models.BooleanField(default=False, db_index=True)
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="validated_ph_statutory_configs",
    )
    validated_at = models.DateTimeField(null=True, blank=True)

    objects = HorillaCompanyManager(related_company_field="company")

    class Meta:
        verbose_name = _("Statutory Configuration")
        verbose_name_plural = _("Statutory Configurations")
        ordering = ["-effective_from", "config_type"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="ragnar_ph_statcfg_co_code_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} ({self.config_type} effective {self.effective_from})"

    def clean(self):
        super().clean()
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError(
                {"effective_to": _("effective_to cannot precede effective_from.")}
            )
        if not isinstance(self.rules_json, dict) or not self.rules_json:
            raise ValidationError({"rules_json": _("rules_json must be a non-empty JSON object.")})

        # Ensure no overlapping active effective date windows for same type + region
        qs = StatutoryConfiguration.objects.filter(
            company_id=self.company_id,
            config_type=self.config_type,
            dole_region_code=self.dole_region_code,
            is_active=True,
        ).exclude(pk=self.pk)
        if self.effective_to:
            qs = qs.filter(effective_from__lte=self.effective_to)
        qs = qs.filter(Q(effective_to__isnull=True) | Q(effective_to__gte=self.effective_from))
        if qs.exists():
            raise ValidationError(
                _("Effective date range overlaps an existing active configuration for this type and region.")
            )


class PayrollProfile(HorillaModel):
    """Guard compensation & statutory identifiers linked 1:1 to GuardProfile and Horilla Contract."""

    BASIS_DAILY = "daily"
    BASIS_MONTHLY = "monthly"
    PAY_BASIS_CHOICES = [
        (BASIS_DAILY, _("Daily Rate")),
        (BASIS_MONTHLY, _("Monthly Rate")),
    ]

    FREQ_SEMI_MONTHLY = "semi_monthly"
    FREQ_MONTHLY = "monthly"
    FREQ_WEEKLY = "weekly"
    FREQ_CHOICES = [
        (FREQ_SEMI_MONTHLY, _("Semi-Monthly")),
        (FREQ_MONTHLY, _("Monthly")),
        (FREQ_WEEKLY, _("Weekly")),
    ]

    guard_profile = models.OneToOneField(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="payroll_profile",
    )
    horilla_contract = models.ForeignKey(
        Contract,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ragnar_payroll_profiles",
    )
    pay_basis = models.CharField(
        max_length=16, choices=PAY_BASIS_CHOICES, default=BASIS_DAILY
    )
    base_rate = models.DecimalField(max_digits=12, decimal_places=2)
    daily_equivalent_divisor = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("26.00"),
        help_text=_("Divisor for converting monthly rate to daily equivalent (e.g., 26.00 or 26.08)."),
    )
    pay_frequency = models.CharField(
        max_length=20, choices=FREQ_CHOICES, default=FREQ_SEMI_MONTHLY
    )
    dole_region_code = models.CharField(max_length=32, blank=True, default="")
    tax_exempt_minimum_wage = models.BooleanField(default=False)
    de_minimis_allowance = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    other_taxable_allowance = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    # Confidential statutory/banking identifiers (never exposed on client endpoints)
    sss_number = models.CharField(max_length=32, blank=True, default="")
    philhealth_number = models.CharField(max_length=32, blank=True, default="")
    pagibig_number = models.CharField(max_length=32, blank=True, default="")
    tin = models.CharField(max_length=32, blank=True, default="")
    bank_name = models.CharField(max_length=80, blank=True, default="")
    bank_account_number = models.CharField(max_length=64, blank=True, default="")
    bank_account_holder = models.CharField(max_length=120, blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Philippine Payroll Profile")
        verbose_name_plural = _("Philippine Payroll Profiles")

    def __str__(self) -> str:
        return f"PayrollProfile {self.guard_profile.personnel_number} ({self.pay_basis} {self.base_rate})"

    def clean(self):
        super().clean()
        if self.base_rate <= Decimal("0.00"):
            raise ValidationError({"base_rate": _("Base rate must be greater than zero.")})
        if self.daily_equivalent_divisor <= Decimal("0.00"):
            raise ValidationError(
                {"daily_equivalent_divisor": _("Divisor must be greater than zero.")}
            )


class PayrollPeriod(HorillaModel):
    """Payroll cutoff period with irreversible FINALIZED / PAID locking."""

    CUTOFF_FIRST_HALF = "first_half"
    CUTOFF_SECOND_HALF = "second_half"
    CUTOFF_MONTHLY = "monthly"
    CUTOFF_CHOICES = [
        (CUTOFF_FIRST_HALF, _("1st Half (1-15)")),
        (CUTOFF_SECOND_HALF, _("2nd Half (16-End)")),
        (CUTOFF_MONTHLY, _("Full Month")),
    ]

    STATUS_DRAFT = "draft"
    STATUS_COMPUTED = "computed"
    STATUS_REVIEWED = "reviewed"
    STATUS_FINALIZED = "finalized"
    STATUS_PAID = "paid"
    STATUS_CHOICES = [
        (STATUS_DRAFT, _("Draft")),
        (STATUS_COMPUTED, _("Computed")),
        (STATUS_REVIEWED, _("Reviewed")),
        (STATUS_FINALIZED, _("Finalized (Locked)")),
        (STATUS_PAID, _("Paid (Locked)")),
    ]

    LOCKED_STATUSES = frozenset({STATUS_FINALIZED, STATUS_PAID})

    ALLOWED_TRANSITIONS = {
        STATUS_DRAFT: {STATUS_COMPUTED},
        STATUS_COMPUTED: {STATUS_DRAFT, STATUS_REVIEWED},
        STATUS_REVIEWED: {STATUS_COMPUTED, STATUS_FINALIZED},
        STATUS_FINALIZED: {STATUS_PAID},
        STATUS_PAID: set(),
    }

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="ph_payroll_periods",
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ph_payroll_periods",
    )
    period_code = models.CharField(max_length=40, unique=True)
    period_start = models.DateField(db_index=True)
    period_end = models.DateField(db_index=True)
    pay_date = models.DateField()
    cutoff_type = models.CharField(
        max_length=20, choices=CUTOFF_CHOICES, default=CUTOFF_FIRST_HALF
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True
    )
    horilla_batch = models.OneToOneField(
        PayrollBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ragnar_ph_period",
    )
    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="finalized_ph_periods",
    )
    finalized_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paid_ph_periods",
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    bank_export_reference = models.CharField(max_length=80, blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="company")

    class Meta:
        verbose_name = _("Payroll Period")
        verbose_name_plural = _("Payroll Periods")
        ordering = ["-period_end", "-id"]

    def __str__(self) -> str:
        return f"{self.period_code} ({self.period_start} to {self.period_end}) [{self.status}]"

    def clean(self):
        super().clean()
        if self.period_end < self.period_start:
            raise ValidationError({"period_end": _("period_end cannot precede period_start.")})
        if self.pk:
            prev_status = (
                PayrollPeriod.objects.filter(pk=self.pk)
                .values_list("status", flat=True)
                .first()
            )
            if prev_status and prev_status != self.status:
                allowed = self.ALLOWED_TRANSITIONS.get(prev_status, set())
                if self.status not in allowed:
                    raise ValidationError(
                        {
                            "status": _(
                                "Transition from '%(prev)s' to '%(new)s' is forbidden; finalized/paid payroll is immutable."
                            )
                            % {"prev": prev_status, "new": self.status}
                        }
                    )

    def delete(self, *args, **kwargs):
        if self.status in self.LOCKED_STATUSES:
            raise ProtectedError(
                "Finalized or paid payroll periods are immutable and cannot be deleted.",
                [self],
            )
        return super().delete(*args, **kwargs)


class PayrollLine(HorillaModel):
    """Per-guard Decimal payslip ledger line within a PayrollPeriod."""

    payroll_period = models.ForeignKey(
        PayrollPeriod,
        on_delete=models.PROTECT,
        related_name="lines",
    )
    payroll_profile = models.ForeignKey(
        PayrollProfile,
        on_delete=models.PROTECT,
        related_name="payroll_lines",
    )
    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="payroll_lines",
    )

    days_worked = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    basic_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    overtime_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    night_diff_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    holiday_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    rest_day_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    taxable_allowances = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    non_taxable_allowances = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    adjustments_net = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    gross_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    sss_employee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    sss_employer = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    philhealth_employee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    philhealth_employer = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    pagibig_employee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    pagibig_employer = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    taxable_income = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    withholding_tax = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    other_deductions = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    net_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    computation_breakdown = models.JSONField(default=dict, blank=True)
    is_locked = models.BooleanField(default=False, db_index=True)

    objects = HorillaCompanyManager(related_company_field="payroll_period__company")

    class Meta:
        verbose_name = _("Payroll Line")
        verbose_name_plural = _("Payroll Lines")
        constraints = [
            models.UniqueConstraint(
                fields=["payroll_period", "guard_profile"],
                name="ragnar_ph_line_period_guard_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.payroll_period.period_code} - {self.guard_profile.personnel_number}: {self.net_pay}"

    def save(self, *args, **kwargs):
        if self.pk:
            was_locked = (
                PayrollLine.objects.filter(pk=self.pk)
                .values_list("is_locked", flat=True)
                .first()
            )
            if was_locked or self.payroll_period.status in PayrollPeriod.LOCKED_STATUSES:
                raise ValidationError(
                    _("Locked/finalized payroll lines cannot be modified; issue a PayrollAdjustment in a later period.")
                )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.is_locked or self.payroll_period.status in PayrollPeriod.LOCKED_STATUSES:
            raise ProtectedError(
                "Locked/finalized payroll lines cannot be deleted.",
                [self],
            )
        return super().delete(*args, **kwargs)


class PayrollAdjustment(HorillaModel):
    """Explicit post-finalization correction or lawful adjustment applied to an open PayrollPeriod."""

    TYPE_EARNING = "earning"
    TYPE_DEDUCTION = "deduction"
    TYPE_RETRO_PAY = "retro_pay"
    TYPE_STATUTORY_CORRECTION = "statutory_correction"
    TYPE_CHOICES = [
        (TYPE_EARNING, _("Additional Earning")),
        (TYPE_DEDUCTION, _("Lawful Deduction")),
        (TYPE_RETRO_PAY, _("Retroactive Pay Adjustment")),
        (TYPE_STATUTORY_CORRECTION, _("Statutory Correction")),
    ]

    APPROVAL_PENDING = "pending"
    APPROVAL_APPROVED = "approved"
    APPROVAL_REJECTED = "rejected"
    APPROVAL_CHOICES = [
        (APPROVAL_PENDING, _("Pending")),
        (APPROVAL_APPROVED, _("Approved")),
        (APPROVAL_REJECTED, _("Rejected")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="payroll_adjustments",
    )
    target_period = models.ForeignKey(
        PayrollPeriod,
        on_delete=models.PROTECT,
        related_name="adjustments",
    )
    source_period = models.ForeignKey(
        PayrollPeriod,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="downstream_adjustments",
        help_text=_("Optional finalized period being corrected."),
    )
    adjustment_type = models.CharField(max_length=32, choices=TYPE_CHOICES)
    description = models.CharField(max_length=255)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text=_("Positive for earnings/credits; negative or deduction-typed for deductions."),
    )
    is_taxable = models.BooleanField(default=True)
    approval_status = models.CharField(
        max_length=20, choices=APPROVAL_CHOICES, default=APPROVAL_PENDING, db_index=True
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_ph_adjustments",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    objects = HorillaCompanyManager(related_company_field="target_period__company")

    class Meta:
        verbose_name = _("Payroll Adjustment")
        verbose_name_plural = _("Payroll Adjustments")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} {self.adjustment_type}: {self.amount}"

    def clean(self):
        super().clean()
        if self.target_period_id:
            live_status = (
                PayrollPeriod.objects.filter(pk=self.target_period_id)
                .values_list("status", flat=True)
                .first()
            )
            if live_status in PayrollPeriod.LOCKED_STATUSES:
                raise ValidationError(
                    {"target_period": _("Adjustments cannot target an already finalized or paid period.")}
                )
