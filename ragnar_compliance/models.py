"""RA 11917 Security Compliance models: LESP, Background Checks, Training, Alerts, Eligibility."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from base.horilla_company_manager import HorillaCompanyManager
from horilla.models import HorillaModel
from horilla_documents.models import Document
from ragnar_guards.models import GuardProfile
from ragnar_org.models import SecurityPost


class SecurityLicense(HorillaModel):
    """PNP-SOSIA License to Exercise Security Profession (LESP) and firearm permit tracking."""

    CAT_SG = "sg"
    CAT_LG = "lg"
    CAT_SO = "so"
    CAT_SC = "sc"
    CAT_CS = "cs"
    CAT_PI = "pi"
    CATEGORY_CHOICES = [
        (CAT_SG, _("Security Guard (SG)")),
        (CAT_LG, _("Lady Guard (LG)")),
        (CAT_SO, _("Security Officer (SO)")),
        (CAT_SC, _("Security Consultant (SC)")),
        (CAT_CS, _("Certified Security Specialist (CS)")),
        (CAT_PI, _("Private Investigator (PI)")),
    ]

    VERIFY_PENDING = "pending"
    VERIFY_VERIFIED = "verified"
    VERIFY_REJECTED = "rejected"
    VERIFY_REVOKED = "revoked"
    VERIFICATION_CHOICES = [
        (VERIFY_PENDING, _("Pending Verification")),
        (VERIFY_VERIFIED, _("Verified")),
        (VERIFY_REJECTED, _("Rejected")),
        (VERIFY_REVOKED, _("Revoked / Suspended")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="licenses",
    )
    license_number = models.CharField(max_length=64, unique=True)
    license_category = models.CharField(
        max_length=16, choices=CATEGORY_CHOICES, default=CAT_SG
    )
    issuing_authority = models.CharField(max_length=120, default="PNP-SOSIA")
    issued_date = models.DateField()
    expiry_date = models.DateField(db_index=True)
    firearm_permit_no = models.CharField(max_length=64, blank=True, default="")
    firearm_permit_expiry = models.DateField(null=True, blank=True)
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
        related_name="verified_security_licenses",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    notify_days_before = models.PositiveSmallIntegerField(default=60)
    document = models.ForeignKey(
        Document,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="security_licenses",
    )
    notes = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Security License (LESP)")
        verbose_name_plural = _("Security Licenses (LESP)")
        ordering = ["-expiry_date"]
        indexes = [
            models.Index(
                fields=["guard_profile", "verification_status", "expiry_date"],
                name="ragnar_lic_grd_st_exp_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.license_number} ({self.guard_profile.personnel_number})"

    def clean(self):
        super().clean()
        if self.issued_date and self.expiry_date and self.expiry_date <= self.issued_date:
            raise ValidationError(
                {"expiry_date": _("License expiry date must be after issued date.")}
            )
        if self.document_id and self.guard_profile_id:
            if self.document.employee_id_id != self.guard_profile.employee_id:
                raise ValidationError(
                    {"document": _("Linked document must belong to the guard's employee record.")}
                )

    def is_valid_on(self, check_date=None) -> bool:
        target = check_date or timezone.localdate()
        return (
            self.is_active
            and self.verification_status == self.VERIFY_VERIFIED
            and self.issued_date <= target <= self.expiry_date
        )


class BackgroundCheck(HorillaModel):
    """Pre-deployment & periodic security clearance verification records."""

    TYPE_NBI = "nbi"
    TYPE_POLICE = "police"
    TYPE_BARANGAY = "barangay"
    TYPE_DRUG_TEST = "drug_test"
    TYPE_NEURO_PSYCH = "neuro_psych"
    TYPE_EMPLOYMENT = "employment_ref"
    TYPE_OTHER = "other"
    CHECK_TYPE_CHOICES = [
        (TYPE_NBI, _("NBI Clearance")),
        (TYPE_POLICE, _("Police Clearance")),
        (TYPE_BARANGAY, _("Barangay Clearance")),
        (TYPE_DRUG_TEST, _("Drug Test")),
        (TYPE_NEURO_PSYCH, _("Neuro-Psychiatric Evaluation")),
        (TYPE_EMPLOYMENT, _("Employment Reference Check")),
        (TYPE_OTHER, _("Other Verification")),
    ]

    RESULT_PENDING = "pending"
    RESULT_CLEAR = "clear"
    RESULT_FLAGGED = "flagged"
    RESULT_FAILED = "failed"
    RESULT_CHOICES = [
        (RESULT_PENDING, _("Pending")),
        (RESULT_CLEAR, _("Clear / Passed")),
        (RESULT_FLAGGED, _("Flagged for Review")),
        (RESULT_FAILED, _("Failed")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="background_checks",
    )
    check_type = models.CharField(max_length=24, choices=CHECK_TYPE_CHOICES, db_index=True)
    reference_number = models.CharField(max_length=80, blank=True, default="")
    issued_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    result = models.CharField(
        max_length=20, choices=RESULT_CHOICES, default=RESULT_PENDING, db_index=True
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_background_checks",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    document = models.ForeignKey(
        Document,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="background_checks",
    )
    notes = models.TextField(blank=True, default="")

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Background Check")
        verbose_name_plural = _("Background Checks")
        ordering = ["-issued_date", "-id"]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} - {self.get_check_type_display()} ({self.result})"


class TrainingRecord(HorillaModel):
    """Security training, retraining, firearm proficiency, and certification records."""

    TYPE_PLSC = "plsc"
    TYPE_RETRAINING = "retraining"
    TYPE_FIREARMS = "firearms_proficiency"
    TYPE_FIRST_AID = "first_aid_bls"
    TYPE_FIRE_SAFETY = "fire_safety"
    TYPE_VIP = "vip_protection"
    TYPE_OTHER = "other"
    TRAINING_TYPE_CHOICES = [
        (TYPE_PLSC, _("Pre-Licensing Security Course (PLSC)")),
        (TYPE_RETRAINING, _("Mandatory Retraining / Refresher")),
        (TYPE_FIREARMS, _("Firearms Proficiency")),
        (TYPE_FIRST_AID, _("First Aid / BLS")),
        (TYPE_FIRE_SAFETY, _("Fire Safety & Emergency Response")),
        (TYPE_VIP, _("VIP / Executive Protection")),
        (TYPE_OTHER, _("Other Certification")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="training_records",
    )
    training_type = models.CharField(max_length=32, choices=TRAINING_TYPE_CHOICES)
    course_name = models.CharField(max_length=180)
    provider = models.CharField(max_length=150, blank=True, default="")
    certificate_number = models.CharField(max_length=80, blank=True, default="")
    completed_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    hours_completed = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    passed = models.BooleanField(default=True)
    document = models.ForeignKey(
        Document,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="training_records",
    )

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Training Record")
        verbose_name_plural = _("Training Records")
        ordering = ["-completed_date"]

    def __str__(self) -> str:
        return f"{self.guard_profile.personnel_number} - {self.course_name}"


class ComplianceAlert(HorillaModel):
    """Actionable expiry and compliance alerts per guard."""

    TYPE_LESP_EXPIRING = "lesp_expiring"
    TYPE_LESP_EXPIRED = "lesp_expired"
    TYPE_CLEARANCE_EXPIRING = "clearance_expiring"
    TYPE_CLEARANCE_EXPIRED = "clearance_expired"
    TYPE_TRAINING_EXPIRED = "training_expired"
    TYPE_CHOICES = [
        (TYPE_LESP_EXPIRING, _("LESP Expiring Soon")),
        (TYPE_LESP_EXPIRED, _("LESP Expired")),
        (TYPE_CLEARANCE_EXPIRING, _("Clearance Expiring Soon")),
        (TYPE_CLEARANCE_EXPIRED, _("Clearance Expired")),
        (TYPE_TRAINING_EXPIRED, _("Training / Certification Expired")),
    ]

    SEV_INFO = "info"
    SEV_WARNING = "warning"
    SEV_CRITICAL = "critical"
    SEVERITY_CHOICES = [
        (SEV_INFO, _("Info")),
        (SEV_WARNING, _("Warning")),
        (SEV_CRITICAL, _("Critical")),
    ]

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="compliance_alerts",
    )
    alert_type = models.CharField(max_length=32, choices=TYPE_CHOICES, db_index=True)
    severity = models.CharField(max_length=16, choices=SEVERITY_CHOICES, default=SEV_WARNING)
    reference_model = models.CharField(max_length=64, blank=True, default="")
    reference_id = models.PositiveBigIntegerField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    message = models.TextField()
    is_resolved = models.BooleanField(default=False, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_compliance_alerts",
    )

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Compliance Alert")
        verbose_name_plural = _("Compliance Alerts")
        ordering = ["is_resolved", "-created_at"]

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.guard_profile.personnel_number}: {self.alert_type}"


class EligibilityAssessment(HorillaModel):
    """Server-side deployment eligibility snapshot evaluated before assignments/scheduling."""

    guard_profile = models.ForeignKey(
        GuardProfile,
        on_delete=models.PROTECT,
        related_name="eligibility_assessments",
    )
    target_post = models.ForeignKey(
        SecurityPost,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eligibility_assessments",
    )
    effective_date = models.DateField(default=timezone.localdate)
    is_eligible = models.BooleanField(default=False, db_index=True)
    blocking_reasons = models.JSONField(default=list, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    assessed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="performed_eligibility_assessments",
    )
    assessed_at = models.DateTimeField(default=timezone.now)

    objects = HorillaCompanyManager(related_company_field="guard_profile__branch__company")

    class Meta:
        verbose_name = _("Eligibility Assessment")
        verbose_name_plural = _("Eligibility Assessments")
        ordering = ["-assessed_at", "-id"]

    def __str__(self) -> str:
        status_str = "ELIGIBLE" if self.is_eligible else "BLOCKED"
        return f"{self.guard_profile.personnel_number} - {status_str} ({self.effective_date})"
