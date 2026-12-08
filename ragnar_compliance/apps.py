from django.apps import AppConfig


class RagnarComplianceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ragnar_compliance"
    verbose_name = "Ragnar Security Compliance"

    def ready(self):
        from auditlog.registry import auditlog
        from .models import (
            BackgroundCheck,
            ComplianceAlert,
            EligibilityAssessment,
            SecurityLicense,
            TrainingRecord,
        )

        for model in (
            SecurityLicense,
            BackgroundCheck,
            TrainingRecord,
            ComplianceAlert,
            EligibilityAssessment,
        ):
            if not auditlog.contains(model):
                auditlog.register(model, serialize_data=True)
