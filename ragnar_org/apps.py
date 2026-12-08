from django.apps import AppConfig


class RagnarOrgConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ragnar_org"
    verbose_name = "Ragnar Organization & Sites"

    def ready(self):
        from auditlog.registry import auditlog
        from .models import (
            Branch,
            ClientAccount,
            ClientSite,
            SecurityPost,
            UserBranchScope,
            UserSiteScope,
        )

        for model in (
            Branch,
            UserBranchScope,
            ClientAccount,
            ClientSite,
            SecurityPost,
            UserSiteScope,
        ):
            if not auditlog.contains(model):
                auditlog.register(model, serialize_data=True)
