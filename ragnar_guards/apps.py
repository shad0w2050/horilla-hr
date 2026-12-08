from django.apps import AppConfig


class RagnarGuardsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ragnar_guards"
    verbose_name = "Ragnar Security Personnel"

    def ready(self):
        from auditlog.registry import auditlog
        from .models import (
            GuardProfile,
            PersonnelDocumentRecord,
            PersonnelHistory,
            SecurityRank,
        )

        for model in (
            SecurityRank,
            GuardProfile,
            PersonnelHistory,
            PersonnelDocumentRecord,
        ):
            if not auditlog.contains(model):
                auditlog.register(model, serialize_data=True)
