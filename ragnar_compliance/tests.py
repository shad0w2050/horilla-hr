from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase

from base.models import Company
from employee.models import Employee, EmployeeWorkInformation
from horilla_auth.models import HorillaUser
from ragnar_guards.models import GuardProfile, SecurityRank
from ragnar_guards.services import register_guard_profile, separate_guard
from ragnar_org.models import Branch, ClientAccount, ClientSite, SecurityPost

from .models import BackgroundCheck, ComplianceAlert, SecurityLicense
from .services import (
    evaluate_guard_eligibility,
    scan_and_generate_compliance_alerts,
    verify_security_license,
)



def _ensure_work_info(employee, company):
    wi, _ = EmployeeWorkInformation.objects.get_or_create(
        employee_id=employee,
        defaults={"company_id": company},
    )
    if getattr(wi, "company_id_id", getattr(getattr(wi, "company_id", None), "id", None)) != company.id:
        wi.company_id = company
        wi.save(update_fields=["company_id"])
    return wi

class RagnarComplianceTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(company="Ragnar Security", hq=True)
        self.branch = Branch.objects.create(company=self.company, code="NCR", name="NCR")
        self.client_acc = ClientAccount.objects.create(
            company=self.company, branch=self.branch, client_code="CL1", name="Client 1"
        )
        self.site = ClientSite.objects.create(
            client_account=self.client_acc, branch=self.branch, site_code="S1", name="Site 1"
        )
        self.post_unarmed = SecurityPost.objects.create(
            client_site=self.site, post_code="P1", name="Gate", is_armed=False, minimum_rank_order=1
        )
        self.post_armed = SecurityPost.objects.create(
            client_site=self.site, post_code="P2", name="Armory", is_armed=True, minimum_rank_order=2
        )
        self.rank_sg = SecurityRank.objects.create(
            company=self.company, code="SG", name="Guard", rank_order=1, requires_lesp=True
        )
        self.verifier = HorillaUser.objects.create_user(username="hr_ver", password="Password!123")
        self.guard_user = HorillaUser.objects.create_user(username="g1", password="Password!123")
        self.emp = Employee.objects.create(
            employee_user_id=self.guard_user,
            employee_first_name="Pedro",
            employee_last_name="Santos",
            email="pedro@ragnar.test",
        )
        _ensure_work_info(self.emp, self.company)
        self.guard = register_guard_profile(
            employee=self.emp, branch=self.branch, rank=self.rank_sg
        )

    def test_expired_license_blocks_eligibility(self):
        today = date(2026, 6, 1)
        lic = SecurityLicense.objects.create(
            guard_profile=self.guard,
            license_number="LESP-EXP-001",
            issued_date=date(2024, 1, 1),
            expiry_date=date(2026, 5, 1),
        )
        verify_security_license(
            license_obj=lic,
            verification_status=SecurityLicense.VERIFY_VERIFIED,
            verified_by=self.verifier,
        )
        assessment = evaluate_guard_eligibility(
            self.guard, target_post=self.post_unarmed, as_of_date=today
        )
        self.assertFalse(assessment.is_eligible)
        self.assertTrue(any("expired" in r.lower() for r in assessment.blocking_reasons))

    def test_valid_license_and_armed_rank_checks(self):
        today = date(2026, 6, 1)
        lic = SecurityLicense.objects.create(
            guard_profile=self.guard,
            license_number="LESP-OK-001",
            issued_date=date(2025, 6, 1),
            expiry_date=date(2027, 6, 1),
        )
        verify_security_license(
            license_obj=lic,
            verification_status=SecurityLicense.VERIFY_VERIFIED,
            verified_by=self.verifier,
        )
        ok = evaluate_guard_eligibility(
            self.guard, target_post=self.post_unarmed, as_of_date=today
        )
        self.assertTrue(ok.is_eligible)

        # Armed + higher rank post blocks unarmed rank 1 guard
        blocked = evaluate_guard_eligibility(
            self.guard, target_post=self.post_armed, as_of_date=today
        )
        self.assertFalse(blocked.is_eligible)

    def test_separated_guard_is_ineligible(self):
        today = date(2026, 6, 1)
        lic = SecurityLicense.objects.create(
            guard_profile=self.guard,
            license_number="LESP-OK-002",
            issued_date=date(2025, 1, 1),
            expiry_date=date(2027, 1, 1),
        )
        verify_security_license(
            license_obj=lic,
            verification_status=SecurityLicense.VERIFY_VERIFIED,
            verified_by=self.verifier,
        )
        separate_guard(
            profile=self.guard,
            separation_status=GuardProfile.STATUS_TERMINATED,
            reason="End of contract",
        )
        res = evaluate_guard_eligibility(self.guard, as_of_date=today)
        self.assertFalse(res.is_eligible)

    def test_alert_generation_for_expiring_license(self):
        today = date(2026, 6, 1)
        lic = SecurityLicense.objects.create(
            guard_profile=self.guard,
            license_number="LESP-SOON-003",
            issued_date=date(2024, 7, 1),
            expiry_date=today + timedelta(days=20),
            notify_days_before=30,
        )
        verify_security_license(
            license_obj=lic,
            verification_status=SecurityLicense.VERIFY_VERIFIED,
            verified_by=self.verifier,
        )
        created = scan_and_generate_compliance_alerts(as_of_date=today)
        self.assertEqual(created, 1)
        self.assertEqual(ComplianceAlert.objects.filter(guard_profile=self.guard).count(), 1)
