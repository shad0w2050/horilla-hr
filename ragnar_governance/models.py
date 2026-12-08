"""Performance evaluations, disciplinary cases, privileged MFA, and immutable audit events."""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import ProtectedError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from base.horilla_company_manager import HorillaCompanyManager
from employee.models import DisciplinaryAction, Employee
from horilla.models import HorillaModel
from ragnar_guards.models import GuardProfile
from ragnar_org.models import Branch, ClientSite


class GuardEvaluation(HorillaModel):
    """Performance evaluation & KPI tracking per guard and period."""

    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_ACKNOWLEDGED = "acknowledged"
    STATUS_CHOICES = [
        (STATUS_DRAFT, _("Draft")),
        (STATUS_SUBMITTED, _("Submitted")),
        (STATUS_ACKNOWLEDGED, _("Acknowledged by Guard")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="evaluations",
    )
    evaluator = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conducted_guard_evaluations",
    )
    period_start = models.DateField()
    period_end = models.DateField()
    attendance_punctuality_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    compliance_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    post_discipline_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    client_feedback_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    overall_score = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00"), editable=False
    )
    kpi_metrics = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True
    )
    comments = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Guard Evaluation")
        verbose_name_plural = _("Guard Evaluations")
        ordering = ["-period_end", "-id"]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} Evaluation ({self.period_start} - {self.period_end})"

    def clean(self):
        super().clean()
        if self.period_end < self.period_start:
            raise ValidationError({"period_end": _("period_end cannot precede period_start.")})

    def save(self, *args, **kwargs):
        self.overall_score = (
            (
                Decimal(self.attendance_punctuality_score)
                + Decimal(self.compliance_score)
                + Decimal(self.post_discipline_score)
                + Decimal(self.client_feedback_score)
            )
            / Decimal("4")
        ).quantize(Decimal("0.01"))
        super().save(*args, **kwargs)


class DisciplinaryCase(HorillaModel):
    """Administrative investigation & corrective action workflow extending Horilla DisciplinaryAction."""

    CAT_AWOL = "attendance_awol"
    CAT_ABANDONMENT = "post_abandonment"
    CAT_GROOMING = "uniform_grooming"
    CAT_INSUBORDINATION = "insubordination"
    CAT_FIREARM = "firearm_safety"
    CAT_CLIENT_COMPLAINT = "client_complaint"
    CAT_INTEGRITY = "integrity"
    CAT_OTHER = "other"
    CATEGORY_CHOICES = [
        (CAT_AWOL, _("Attendance / AWOL")),
        (CAT_ABANDONMENT, _("Post Abandonment / Sleeping on Post")),
        (CAT_GROOMING, _("Uniform & Grooming")),
        (CAT_INSUBORDINATION, _("Insubordination")),
        (CAT_FIREARM, _("Firearm / Equipment Safety Violation")),
        (CAT_CLIENT_COMPLAINT, _("Client Service Complaint")),
        (CAT_INTEGRITY, _("Integrity / Misconduct")),
        (CAT_OTHER, _("Other")),
    ]

    SEV_MINOR = "minor"
    SEV_MODERATE = "moderate"
    SEV_MAJOR = "major"
    SEV_GRAVE = "grave"
    SEVERITY_CHOICES = [
        (SEV_MINOR, _("Minor")),
        (SEV_MODERATE, _("Moderate")),
        (SEV_MAJOR, _("Major")),
        (SEV_GRAVE, _("Grave")),
    ]

    STATUS_REPORTED = "reported"
    STATUS_INVESTIGATING = "under_investigation"
    STATUS_NTE_ISSUED = "nte_issued"
    STATUS_HEARING = "hearing_scheduled"
    STATUS_RESOLVED = "resolved"
    STATUS_DISMISSED = "dismissed"
    STATUS_CHOICES = [
        (STATUS_REPORTED, _("Reported")),
        (STATUS_INVESTIGATING, _("Under Investigation")),
        (STATUS_NTE_ISSUED, _("Notice to Explain (NTE) Issued")),
        (STATUS_HEARING, _("Administrative Hearing Scheduled")),
        (STATUS_RESOLVED, _("Resolved")),
        (STATUS_DISMISSED, _("Dismissed")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="disciplinary_cases",
    )
    horilla_action = models.ForeignKey(
        DisciplinaryAction,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ragnar_cases",
    )
    client_site = models.ForeignKey(
        ClientSite,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_cases",
    )
    case_number = models.CharField(max_length=40, unique=True)
    incident_date = models.DateField(db_index=True)
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, db_index=True)
    severity = models.CharField(max_length=16, choices=SEVERITY_CHOICES, default=SEV_MINOR)
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_REPORTED, db_index=True
    )
    summary = models.TextField()
    investigation_findings = models.TextField(blank=True, default="")
    corrective_action = models.CharField(max_length=255, blank=True, default="")
    suspension_days = models.PositiveSmallIntegerField(default=0)
    investigator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="investigated_ragnar_cases",
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_ragnar_cases",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Disciplinary Case")
        verbose_name_plural = _("Disciplinary Cases")
        ordering = ["-incident_date", "-id"]

    def __str__(self) -> str:
        return f"{self.case_number} - {self.guard_profile.personnel_number} ({self.status})"


class PrivilegedMFADevice(HorillaModel):
    """TOTP MFA device for privileged accounts (Superuser, HR, Finance, Management)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ragnar_mfa_device",
    )
    totp_secret = models.CharField(max_length=64)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Privileged MFA Device")
        verbose_name_plural = _("Privileged MFA Devices")

    def __str__(self) -> str:
        return f"MFA({self.user.username}, verified={self.is_verified})"


class AuditEvent(models.Model):
    """Immutable append-only governance & security audit trail (confidential data scrubbed)."""

    CAT_AUTH = "auth"
    CAT_RBAC = "rbac"
    CAT_COMPLIANCE = "compliance"
    CAT_DEPLOYMENT = "deployment"
    CAT_PAYROLL = "payroll"
    CAT_DISCIPLINE = "discipline"
    CAT_PRIVACY = "privacy"
    CAT_INTEGRATION = "integration"
    CATEGORY_CHOICES = [
        (CAT_AUTH, _("Authentication / MFA")),
        (CAT_RBAC, _("RBAC & Scope Access")),
        (CAT_COMPLIANCE, _("Compliance & Licensing")),
        (CAT_DEPLOYMENT, _("Deployments & Scheduling")),
        (CAT_PAYROLL, _("Payroll & Financial")),
        (CAT_DISCIPLINE, _("Discipline & Investigations")),
        (CAT_PRIVACY, _("Document & Privacy Access")),
        (CAT_INTEGRATION, _("External Integration Interface")),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ragnar_audit_events",
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    event_category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, db_index=True)
    action = models.CharField(max_length=100, db_index=True)
    target_model = models.CharField(max_length=80, blank=True, default="")
    target_id = models.CharField(max_length=64, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata_json = models.JSONField(default=dict, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name = _("Audit Event")
        verbose_name_plural = _("Audit Events")
        ordering = ["-occurred_at", "-id"]
        indexes = [
            models.Index(
                fields=["event_category", "-occurred_at"],
                name="ragnar_audit_cat_dt_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"[{self.event_category}] {self.action} @ {self.occurred_at}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError(_("AuditEvent records are immutable and cannot be modified."))
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ProtectedError("AuditEvent records cannot be deleted.", [self])
