"""Management command to scan LESP & clearance expiries and generate ComplianceAlerts."""

from django.core.management.base import BaseCommand

from ragnar_compliance.services import scan_and_generate_compliance_alerts


class Command(BaseCommand):
    help = "Scan active security licenses and clearances and create ComplianceAlerts."

    def handle(self, *args, **options):
        created = scan_and_generate_compliance_alerts()
        self.stdout.write(self.style.SUCCESS(f"Compliance scan complete. Created {created} alert(s)."))
