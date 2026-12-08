"""Management command to verify Ragnar Security deployment & payroll statutory readiness."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from base.models import Company
from ragnar_payroll_ph.models import StatutoryConfiguration


class Command(BaseCommand):
    help = "Check production-approved Philippine statutory configurations for active companies."

    def handle(self, *args, **options):
        today = timezone.localdate()
        required_types = [
            StatutoryConfiguration.TYPE_SSS,
            StatutoryConfiguration.TYPE_PHILHEALTH,
            StatutoryConfiguration.TYPE_PAGIBIG,
            StatutoryConfiguration.TYPE_BIR,
            StatutoryConfiguration.TYPE_DOLE_PREMIUMS,
        ]
        missing = []
        for company in Company.objects.all():
            for cfg_type in required_types:
                exists = StatutoryConfiguration.objects.filter(
                    company=company,
                    config_type=cfg_type,
                    is_active=True,
                    approved_for_production=True,
                    effective_from__lte=today,
                ).exists()
                if not exists:
                    missing.append(f"{company.company}: {cfg_type}")
        if missing:
            self.stdout.write(self.style.WARNING("Missing production-approved statutory configs: " + ", ".join(missing)))
        else:
            self.stdout.write(self.style.SUCCESS("All required statutory configurations are active and approved."))
