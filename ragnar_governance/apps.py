from django.apps import AppConfig


class RagnarGovernanceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ragnar_governance"
    verbose_name = "Ragnar Governance, Analytics & Security"

    def ready(self):
        from auditlog.registry import auditlog
        from .models import (
            DisciplinaryCase,
            GuardEvaluation,
            PrivilegedMFADevice,
        )

        for model in (GuardEvaluation, DisciplinaryCase, PrivilegedMFADevice):
            if not auditlog.contains(model):
                auditlog.register(model, serialize_data=True)
