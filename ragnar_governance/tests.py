from datetime import date

from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from rest_framework.test import APIClient

from base.models import Company
from employee.models import Employee, EmployeeWorkInformation
from horilla_auth.models import HorillaUser
from horilla_documents.models import Document
from ragnar_guards.models import PersonnelDocumentRecord, SecurityRank
from ragnar_guards.services import register_guard_profile
from ragnar_org.models import Branch, UserBranchScope

from .mfa import compute_totp, generate_totp_secret, verify_totp
from .models import AuditEvent, GuardEvaluation
from .services import log_audit_event



def _ensure_work_info(employee, company):
    wi, _ = EmployeeWorkInformation.objects.get_or_create(
        employee_id=employee,
        defaults={"company_id": company},
    )
    if getattr(wi, "company_id_id", getattr(getattr(wi, "company_id", None), "id", None)) != company.id:
        wi.company_id = company
        wi.save(update_fields=["company_id"])
    return wi

class RagnarGovernanceSecurityTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(company="Ragnar Security", hq=True)
        self.branch_a = Branch.objects.create(company=self.company, code="NCR", name="NCR")
        self.branch_b = Branch.objects.create(company=self.company, code="CEB", name="Cebu")
        self.rank = SecurityRank.objects.create(company=self.company, code="SG", name="Guard")
        self.guard_user = HorillaUser.objects.create_user(username="g_sec", password="Password!123")
        emp = Employee.objects.create(
            employee_user_id=self.guard_user,
            employee_first_name="Guard",
            employee_last_name="Sec",
            email="gsec@ragnar.test",
        )
        _ensure_work_info(emp, self.company)
        self.guard = register_guard_profile(employee=emp, branch=self.branch_a, rank=self.rank)

        self.ops_user = HorillaUser.objects.create_user(username="ops_sec", password="Password!123")
        ops_emp = Employee.objects.create(
            employee_user_id=self.ops_user,
            employee_first_name="Ops",
            employee_last_name="Sec",
            email="opssec@ragnar.test",
        )
        _ensure_work_info(ops_emp, self.company)
        UserBranchScope.objects.create(
            user=self.ops_user,
            branch=self.branch_a,
            role_scope=UserBranchScope.ROLE_OPERATIONS,
        )

    def test_totp_mfa_generation_and_verification(self):
        secret = generate_totp_secret()
        code = compute_totp(secret, for_time=1700000000)
        self.assertEqual(len(code), 6)
        self.assertTrue(verify_totp(secret, compute_totp(secret)))
        self.assertFalse(verify_totp(secret, "000000") and compute_totp(secret) != "000000")

    def test_audit_event_immutability_and_sensitive_scrubbing(self):
        ev = log_audit_event(
            actor=self.ops_user,
            branch=self.branch_a,
            event_category=AuditEvent.CAT_PAYROLL,
            action="test_scrub",
            metadata={"bank_account_number": "1234567890", "note": "ok"},
        )
        self.assertEqual(ev.metadata_json["bank_account_number"], "[REDACTED]")
        self.assertEqual(ev.metadata_json["note"], "ok")
        with self.assertRaises(ValidationError):
            ev.save()
        with self.assertRaises(ProtectedError):
            ev.delete()

    def test_analytics_role_separation_and_shadow_nexus_disabled(self):
        api = APIClient()
        api.force_authenticate(user=self.ops_user)
        # Operations user can access operations analytics and shadow-nexus contract
        self.assertEqual(api.get("/api/v1/analytics/operations/").status_code, 200)
        sn = api.get("/api/v1/integrations/shadow-nexus/manifest/")
        self.assertEqual(sn.status_code, 200)
        self.assertFalse(sn.data["live_integration_enabled"])

        # Operations user is denied finance & executive analytics
        self.assertEqual(api.get("/api/v1/analytics/finance/").status_code, 403)
        self.assertEqual(api.get("/api/v1/analytics/executive/").status_code, 403)

    def test_protected_document_download_blocks_unauthorized_user(self):
        doc = Document.objects.create(title="Confidential NBI", employee_id=self.guard.employee)
        rec = PersonnelDocumentRecord.objects.create(
            guard_profile=self.guard,
            document=doc,
            category=PersonnelDocumentRecord.CAT_NBI,
        )
        api = APIClient()
        api.force_authenticate(user=self.ops_user)
        # Operations user cannot download confidential HR document
        self.assertEqual(api.get(f"/api/v1/personnel-documents/{rec.id}/download/").status_code, 403)
