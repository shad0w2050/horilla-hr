from django.apps import AppConfig


class RagnarPayrollPhConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ragnar_payroll_ph"
    verbose_name = "Ragnar Philippine Payroll"

    def ready(self):
        from auditlog.registry import auditlog
        from .models import (
            PayrollAdjustment,
            PayrollLine,
            PayrollPeriod,
            PayrollProfile,
            StatutoryConfiguration,
        )

        for model in (
            StatutoryConfiguration,
            PayrollProfile,
            PayrollPeriod,
            PayrollLine,
            PayrollAdjustment,
        ):
            if not auditlog.contains(model):
                auditlog.register(model, serialize_data=True)
