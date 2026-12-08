"""Automated tests for Guard Registry, Personnel Numbering, History, Separation, and Documents."""

from datetime import date

from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from rest_framework.test import APIClient

from base.models import Company
from employee.models import Employee, EmployeeWorkInformation
from horilla_auth.models import HorillaUser
from horilla_documents.models import Document
from ragnar_org.models import Branch, UserBranchScope

from .models import (
    GuardProfile,
    PersonnelDocumentRecord,
    PersonnelHistory,
    SecurityRank,
)
from .services import (
    register_guard_profile,
    separate_guard,
    transfer_guard_branch,
    verify_personnel_document,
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

class RagnarGuardsWorkflowTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(company="Ragnar Security Group", hq=True)
        self.branch_a = Branch.objects.create(
            company=self.company, code="NCR", name="NCR Branch"
        )
        self.branch_b = Branch.objects.create(
            company=self.company, code="DAV", name="Davao Branch"
        )
        self.rank_sg = SecurityRank.objects.create(
            company=self.company,
            code="SG",
            name="Security Guard",
            rank_order=1,
            requires_lesp=True,
        )

        self.guard_user = HorillaUser.objects.create_user(
            username="guard_001", password="StrongPassword!123"
        )
        self.employee = Employee.objects.create(
            employee_user_id=self.guard_user,
            employee_first_name="Juan",
            employee_last_name="Dela Cruz",
            email="juan@ragnar.test",
        )
        _ensure_work_info(self.employee, self.company)

        self.hr_ncr_user = HorillaUser.objects.create_user(
            username="hr_ncr", password="StrongPassword!123"
        )
        hr_emp = Employee.objects.create(
            employee_user_id=self.hr_ncr_user,
            employee_first_name="HR",
            employee_last_name="NCR",
            email="hr_ncr@ragnar.test",
        )
        _ensure_work_info(hr_emp, self.company)
        UserBranchScope.objects.create(
            user=self.hr_ncr_user,
            branch=self.branch_a,
            role_scope=UserBranchScope.ROLE_HR,
        )
        for codename in ("add_guardprofile", "change_guardprofile", "change_personneldocumentrecord"):
            perm = Permission.objects.filter(codename=codename).first()
            if perm:
                self.hr_ncr_user.user_permissions.add(perm)

    def test_authoritative_employee_and_personnel_number_generation(self):
        profile = register_guard_profile(
            employee=self.employee,
            branch=self.branch_a,
            rank=self.rank_sg,
            hire_date=date(2026, 1, 15),
            recorded_by=self.hr_ncr_user,
        )
        self.assertEqual(profile.personnel_number, "RSG-NCR-2026-00001")
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.badge_id, "RSG-NCR-2026-00001")

        # Duplicate GuardProfile for same authoritative Employee is rejected
        with self.assertRaises(ValidationError):
            register_guard_profile(
                employee=self.employee,
                branch=self.branch_a,
                rank=self.rank_sg,
            )

        # Personnel number cannot be mutated once assigned
        profile.personnel_number = "RSG-FAKE-00001"
        with self.assertRaises(ValidationError):
            profile.clean()

    def test_history_immutability_and_branch_transfer(self):
        profile = register_guard_profile(
            employee=self.employee,
            branch=self.branch_a,
            rank=self.rank_sg,
            hire_date=date(2026, 2, 1),
            recorded_by=self.hr_ncr_user,
        )
        transfer_guard_branch(
            profile=profile,
            new_branch=self.branch_b,
            effective_date=date(2026, 3, 1),
            reason="Operational augmentation",
            recorded_by=self.hr_ncr_user,
        )
        profile.refresh_from_db()
        self.assertEqual(profile.branch_id, self.branch_b.id)
        self.assertEqual(profile.history_entries.count(), 2)

        # Historical records cannot be deleted
        entry = profile.history_entries.first()
        with self.assertRaises(ProtectedError):
            entry.delete()
        with self.assertRaises(ProtectedError):
            profile.delete()

    def test_separation_deactivates_employee_and_blocks_transfer(self):
        profile = register_guard_profile(
            employee=self.employee,
            branch=self.branch_a,
            rank=self.rank_sg,
            recorded_by=self.hr_ncr_user,
        )
        separate_guard(
            profile=profile,
            separation_status=GuardProfile.STATUS_RESIGNED,
            separation_date=date(2026, 4, 1),
            reason="Voluntary resignation",
            recorded_by=self.hr_ncr_user,
        )
        profile.refresh_from_db()
        self.employee.refresh_from_db()
        self.assertTrue(profile.is_separated)
        self.assertFalse(self.employee.is_active)

        with self.assertRaises(ValidationError):
            transfer_guard_branch(
                profile=profile,
                new_branch=self.branch_b,
                reason="Should fail",
            )

    def test_confidential_document_isolation_and_no_self_verification(self):
        profile = register_guard_profile(
            employee=self.employee,
            branch=self.branch_a,
            rank=self.rank_sg,
            recorded_by=self.hr_ncr_user,
        )
        doc = Document.objects.create(
            title="NBI Clearance 2026",
            employee_id=self.employee,
        )
        rec = PersonnelDocumentRecord.objects.create(
            guard_profile=profile,
            document=doc,
            category=PersonnelDocumentRecord.CAT_NBI,
            document_number="NBI-2026-991",
        )

        # Guard cannot verify their own document
        with self.assertRaises(ValidationError):
            verify_personnel_document(
                doc_record=rec,
                verification_status=PersonnelDocumentRecord.VERIFY_VERIFIED,
                verified_by=self.guard_user,
            )

        # Another branch HR cannot access NCR guard's confidential document
        hr_davao = HorillaUser.objects.create_user(
            username="hr_dav", password="StrongPassword!123"
        )
        hr_davao_emp = Employee.objects.create(
            employee_user_id=hr_davao,
            employee_first_name="HR",
            employee_last_name="Davao",
            email="hr_dav@ragnar.test",
        )
        _ensure_work_info(hr_davao_emp, self.company)
        UserBranchScope.objects.create(
            user=hr_davao,
            branch=self.branch_b,
            role_scope=UserBranchScope.ROLE_HR,
        )

        api = APIClient()
        api.force_authenticate(user=hr_davao)
        self.assertEqual(api.get(f"/api/v1/personnel-documents/{rec.id}/").status_code, 403)
        self.assertEqual(api.get(f"/api/v1/personnel/{profile.id}/").status_code, 403)

        # Owner (ESS) can view their own document record
        api.force_authenticate(user=self.guard_user)
        self.assertEqual(api.get(f"/api/v1/personnel-documents/{rec.id}/").status_code, 200)
