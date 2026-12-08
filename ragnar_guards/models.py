"""Security Personnel models extending Horilla's authoritative Employee entity."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import ProtectedError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from base.horilla_company_manager import HorillaCompanyManager
from base.models import Company
from employee.models import Employee
from horilla.models import HorillaModel
from horilla_documents.models import Document
from ragnar_org.models import Branch, code_validator


class SecurityRank(HorillaModel):
    """Configurable security rank hierarchy (e.g., SG, LG, SIC, DC, SO)."""

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="ragnar_security_ranks",
    )
    code = models.CharField(
        max_length=16,
        validators=[code_validator],
        verbose_name=_("Rank Code"),
    )
    name = models.CharField(max_length=100, verbose_name=_("Rank Name"))
    rank_order = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name=_("Hierarchy Level"),
        help_text=_("Higher values represent higher command/post eligibility ranks."),
    )
    requires_lesp = models.BooleanField(
        default=True,
        verbose_name=_("Requires Valid LESP"),
    )
    is_supervisory = models.BooleanField(default=False)
    description = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="company")

    class Meta:
        verbose_name = _("Security Rank")
        verbose_name_plural = _("Security Ranks")
        ordering = ["rank_order", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="ragnar_guards_rank_company_code_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"

    def clean(self):
        super().clean()
        if self.code:
            self.code = self.code.strip().upper()


class PersonnelNumberSequence(models.Model):
    """Per-branch annual atomic counter for deterministic agency personnel IDs."""

    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="personnel_sequences",
    )
    year = models.PositiveIntegerField()
    last_sequence = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = _("Personnel Number Sequence")
        verbose_name_plural = _("Personnel Number Sequences")
        constraints = [
            models.UniqueConstraint(
                fields=["branch", "year"],
                name="ragnar_guards_seq_branch_year_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.branch.code}-{self.year}: {self.last_sequence}"


class GuardProfile(HorillaModel):
    """Security-specific personnel record anchored 1:1 to employee.Employee."""

    STATUS_APPLICANT = "applicant"
    STATUS_PROBATIONARY = "probationary"
    STATUS_REGULAR = "regular"
    STATUS_RELIEVER_POOL = "reliever_pool"
    STATUS_SUSPENDED = "suspended"
    STATUS_ON_LEAVE = "on_leave"
    STATUS_AWOL = "awol"
    STATUS_RESIGNED = "resigned"
    STATUS_TERMINATED = "terminated"
    STATUS_RETIRED = "retired"

    EMPLOYMENT_STATUS_CHOICES = [
        (STATUS_APPLICANT, _("Applicant / Pre-Deployment")),
        (STATUS_PROBATIONARY, _("Probationary")),
        (STATUS_REGULAR, _("Regular")),
        (STATUS_RELIEVER_POOL, _("Reliever Pool")),
        (STATUS_SUSPENDED, _("Suspended")),
        (STATUS_ON_LEAVE, _("On Leave")),
        (STATUS_AWOL, _("AWOL")),
        (STATUS_RESIGNED, _("Resigned")),
        (STATUS_TERMINATED, _("Terminated")),
        (STATUS_RETIRED, _("Retired")),
    ]

    SEPARATED_STATUSES = frozenset(
        {STATUS_RESIGNED, STATUS_TERMINATED, STATUS_RETIRED, STATUS_AWOL}
    )

    employee = models.OneToOneField(
        Employee,
        on_delete=models.PROTECT,
        related_name="guard_profile",
        verbose_name=_("Authoritative Employee Record"),
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="guards",
        verbose_name=_("Home Branch"),
    )
    rank = models.ForeignKey(
        SecurityRank,
        on_delete=models.PROTECT,
        related_name="guards",
        verbose_name=_("Security Rank"),
    )
    personnel_number = models.CharField(
        max_length=40,
        unique=True,
        blank=True,
        verbose_name=_("Agency Personnel Number"),
    )
    employment_status = models.CharField(
        max_length=24,
        choices=EMPLOYMENT_STATUS_CHOICES,
        default=STATUS_PROBATIONARY,
        db_index=True,
    )
    hire_date = models.DateField(null=True, blank=True)
    regularization_date = models.DateField(null=True, blank=True)
    separation_date = models.DateField(null=True, blank=True)
    separation_reason = models.CharField(max_length=255, blank=True, default="")
    firearm_authorized = models.BooleanField(default=False)
    driver_license_no = models.CharField(max_length=64, blank=True, default="")
    height_cm = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    blood_type = models.CharField(max_length=8, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="branch__company")

    class Meta:
        verbose_name = _("Guard Profile")
        verbose_name_plural = _("Guard Profiles")
        ordering = ["personnel_number"]
        indexes = [
            models.Index(
                fields=["branch", "employment_status"],
                name="ragnar_guard_br_stat_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.personnel_number or 'UNASSIGNED'} - {self.employee.get_full_name()}"

    @property
    def is_separated(self) -> bool:
        return (
            self.employment_status in self.SEPARATED_STATUSES
            or self.separation_date is not None
            or not self.employee.is_active
        )

    def clean(self):
        super().clean()
        if self.pk:
            original_pn = (
                GuardProfile.objects.filter(pk=self.pk)
                .values_list("personnel_number", flat=True)
                .first()
            )
            if original_pn and self.personnel_number and self.personnel_number != original_pn:
                raise ValidationError(
                    {"personnel_number": _("Agency personnel number is immutable once assigned.")}
                )
        if self.rank_id and self.branch_id and self.rank.company_id != self.branch.company_id:
            raise ValidationError(
                {"rank": _("Security rank must belong to the same company as the branch.")}
            )
        work_info = getattr(self.employee, "employee_work_info", None) if self.employee_id else None
        if work_info and work_info.company_id_id and self.branch_id:
            if work_info.company_id_id != self.branch.company_id:
                raise ValidationError(
                    {"branch": _("Employee work information company does not match branch company.")}
                )
        if self.employment_status in self.SEPARATED_STATUSES and not self.separation_date:
            self.separation_date = timezone.localdate()

    def save(self, *args, **kwargs):
        from .services import allocate_personnel_number

        self.clean()
        with transaction.atomic():
            if not self.personnel_number:
                ref_date = self.hire_date or timezone.localdate()
                self.personnel_number = allocate_personnel_number(
                    self.branch, year=ref_date.year
                )
            super().save(*args, **kwargs)
            if not self.employee.badge_id:
                Employee.objects.filter(pk=self.employee_id).update(
                    badge_id=self.personnel_number
                )

    def delete(self, *args, **kwargs):
        raise ProtectedError(
            "Guard profiles cannot be hard-deleted; use separation workflow to preserve historical records.",
            [self],
        )


class PersonnelHistory(HorillaModel):
    """Immutable append-only history of personnel status, rank, and branch transitions."""

    EVENT_HIRED = "hired"
    EVENT_RANK_CHANGE = "rank_change"
    EVENT_BRANCH_TRANSFER = "branch_transfer"
    EVENT_STATUS_CHANGE = "status_change"
    EVENT_SEPARATED = "separated"
    EVENT_REINSTATED = "reinstated"
    EVENT_NOTE = "note"
    EVENT_CHOICES = [
        (EVENT_HIRED, _("Hired / Registered")),
        (EVENT_RANK_CHANGE, _("Rank Change")),
        (EVENT_BRANCH_TRANSFER, _("Branch Transfer")),
        (EVENT_STATUS_CHANGE, _("Employment Status Change")),
        (EVENT_SEPARATED, _("Separated")),
        (EVENT_REINSTATED, _("Reinstated")),
        (EVENT_NOTE, _("Administrative Note")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="history_entries",
    )
    event_type = models.CharField(max_length=24, choices=EVENT_CHOICES, db_index=True)
    previous_branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    new_branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    previous_rank = models.ForeignKey(
        SecurityRank,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    new_rank = models.ForeignKey(
        SecurityRank,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    previous_status = models.CharField(max_length=24, blank=True, default="")
    new_status = models.CharField(max_length=24, blank=True, default="")
    effective_date = models.DateField(default=timezone.localdate)
    reason = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_personnel_history",
    )

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Personnel History")
        verbose_name_plural = _("Personnel Histories")
        ordering = ["-effective_date", "-id"]
        indexes = [
            models.Index(
                fields=["guard_profile", "-effective_date"],
                name="ragnar_phist_guard_dt_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} - {self.event_type} ({self.effective_date})"

    def delete(self, *args, **kwargs):
        raise ProtectedError(
            "Historical personnel records are immutable and cannot be deleted.",
            [self],
        )


class PersonnelDocumentRecord(HorillaModel):
    """Security-specific document metadata & verification linked 1:1 to horilla_documents.Document."""

    CAT_NBI = "nbi_clearance"
    CAT_POLICE = "police_clearance"
    CAT_BARANGAY = "barangay_clearance"
    CAT_DRUG_TEST = "drug_test"
    CAT_NEURO = "neuro_psych"
    CAT_MEDICAL = "medical_exam"
    CAT_LESP = "lesp_copy"
    CAT_TRAINING = "training_cert"
    CAT_GOV_ID = "gov_id"
    CAT_OTHER = "other"
    CATEGORY_CHOICES = [
        (CAT_NBI, _("NBI Clearance")),
        (CAT_POLICE, _("Police Clearance")),
        (CAT_BARANGAY, _("Barangay Clearance")),
        (CAT_DRUG_TEST, _("Drug Test")),
        (CAT_NEURO, _("Neuro-Psychiatric Evaluation")),
        (CAT_MEDICAL, _("Medical / Physical Exam")),
        (CAT_LESP, _("LESP License Copy")),
        (CAT_TRAINING, _("Training Certificate")),
        (CAT_GOV_ID, _("Government ID")),
        (CAT_OTHER, _("Other")),
    ]

    VERIFY_PENDING = "pending"
    VERIFY_VERIFIED = "verified"
    VERIFY_REJECTED = "rejected"
    VERIFY_EXPIRED = "expired"
    VERIFICATION_CHOICES = [
        (VERIFY_PENDING, _("Pending Verification")),
        (VERIFY_VERIFIED, _("Verified")),
        (VERIFY_REJECTED, _("Rejected")),
        (VERIFY_EXPIRED, _("Expired")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="document_records",
    )
    document = models.OneToOneField(
        Document,
        on_delete=models.PROTECT,
        related_name="ragnar_metadata",
    )
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, db_index=True)
    document_number = models.CharField(max_length=80, blank=True, default="")
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_CHOICES,
        default=VERIFY_PENDING,
        db_index=True,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_ragnar_documents",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_notes = models.TextField(blank=True, default="")
    is_confidential = models.BooleanField(default=True)

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Personnel Document Record")
        verbose_name_plural = _("Personnel Document Records")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} - {self.get_category_display()}"

    def clean(self):
        super().clean()
        if self.document_id and self.guard_profile_id:
            if self.document.employee_id_id != self.guard_profile.employee_id:
                raise ValidationError(
                    {"document": _("Document employee does not match GuardProfile employee.")}
                )
