from django.apps import AppConfig


class RagnarDeploymentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ragnar_deployments"
    verbose_name = "Ragnar Deployments & Scheduling"

    def ready(self):
        from auditlog.registry import auditlog
        from .models import (
            AttendanceReconciliation,
            DeploymentHistory,
            DutySchedule,
            GuardAssignment,
            ReliefAssignment,
        )

        for model in (
            GuardAssignment,
            DeploymentHistory,
            DutySchedule,
            ReliefAssignment,
            AttendanceReconciliation,
        ):
            if not auditlog.contains(model):
                auditlog.register(model, serialize_data=True)
