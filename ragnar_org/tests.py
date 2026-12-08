"""Automated unit, model, and API branch-isolation tests for ragnar_org."""

from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from base.models import Company
from employee.models import Employee, EmployeeWorkInformation
from horilla_auth.models import HorillaUser

from .models import (
    Branch,
    ClientAccount,
    ClientSite,
    SecurityPost,
    UserBranchScope,
    UserSiteScope,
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

class RagnarOrgBranchIsolationTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(company="Ragnar Security Group", hq=True)
        self.other_company = Company.objects.create(company="Other Agency", hq=False)

        self.branch_ncr = Branch.objects.create(
            company=self.company,
            code="NCR",
            name="NCR Main Branch",
            dole_region_code="NCR",
            is_head_office=True,
        )
        self.branch_cebu = Branch.objects.create(
            company=self.company,
            code="CEB",
            name="Cebu Branch",
            dole_region_code="R-VII",
        )

        self.client_ncr = ClientAccount.objects.create(
            company=self.company,
            branch=self.branch_ncr,
            client_code="CL-NCR-01",
            name="Metro Logistics Corp",
        )
        self.client_cebu = ClientAccount.objects.create(
            company=self.company,
            branch=self.branch_cebu,
            client_code="CL-CEB-01",
            name="Visayas Port Terminal",
        )

        self.site_ncr = ClientSite.objects.create(
            client_account=self.client_ncr,
            branch=self.branch_ncr,
            site_code="SITE-NCR-A",
            name="Taguig Hub",
        )
        self.site_cebu = ClientSite.objects.create(
            client_account=self.client_cebu,
            branch=self.branch_cebu,
            site_code="SITE-CEB-A",
            name="Mandaue Depot",
        )

        self.post_ncr = SecurityPost.objects.create(
            client_site=self.site_ncr,
            post_code="GATE-1",
            name="Main Gate 1",
            is_armed=True,
            required_headcount_per_shift=2,
        )
        self.post_cebu = SecurityPost.objects.create(
            client_site=self.site_cebu,
            post_code="PIER-1",
            name="Pier Gate 1",
        )

        # Operations manager scoped ONLY to NCR
        self.ops_ncr_user = HorillaUser.objects.create_user(
            username="ops_ncr", password="StrongPassword!123"
        )
        emp_ops = Employee.objects.create(
            employee_user_id=self.ops_ncr_user,
            employee_first_name="Ncr",
            employee_last_name="Ops",
            email="ops_ncr@ragnar.test",
        )
        _ensure_work_info(emp_ops, self.company,)
        UserBranchScope.objects.create(
            user=self.ops_ncr_user,
            branch=self.branch_ncr,
            role_scope=UserBranchScope.ROLE_OPERATIONS,
            can_manage_all_sites=True,
        )

        # Unscoped user (e.g. regular employee without branch role)
        self.unscoped_user = HorillaUser.objects.create_user(
            username="guard_only", password="StrongPassword!123"
        )
        emp_guard = Employee.objects.create(
            employee_user_id=self.unscoped_user,
            employee_first_name="Guard",
            employee_last_name="User",
            email="guard@ragnar.test",
        )
        _ensure_work_info(emp_guard, self.company,)

    def test_cross_company_branch_rejected_on_client_site(self):
        foreign_branch = Branch.objects.create(
            company=self.other_company,
            code="OTH",
            name="Foreign Branch",
        )
        site = ClientSite(
            client_account=self.client_ncr,
            branch=foreign_branch,
            site_code="BAD-SITE",
            name="Invalid Cross-Company Site",
        )
        with self.assertRaises(ValidationError):
            site.clean()

    def test_unauthorized_branch_access_denied_via_api(self):
        client = APIClient()
        client.force_authenticate(user=self.ops_ncr_user)

        # Allowed branch list only includes NCR
        resp = client.get("/api/v1/branches/")
        self.assertEqual(resp.status_code, 200)
        codes = [row["code"] for row in resp.data["results"]]
        self.assertEqual(codes, ["NCR"])

        # Direct read on Cebu branch, client, site, post is denied (403)
        self.assertEqual(client.get(f"/api/v1/branches/{self.branch_cebu.id}/").status_code, 403)
        self.assertEqual(client.get(f"/api/v1/clients/{self.client_cebu.id}/").status_code, 403)
        self.assertEqual(client.get(f"/api/v1/sites/{self.site_cebu.id}/").status_code, 403)
        self.assertEqual(client.get(f"/api/v1/posts/{self.post_cebu.id}/").status_code, 403)

        # Non-existent ID returns 403 for non-superuser (no existence oracle)
        self.assertEqual(client.get("/api/v1/branches/999999/").status_code, 403)

    def test_site_level_restriction_within_branch(self):
        second_site = ClientSite.objects.create(
            client_account=self.client_ncr,
            branch=self.branch_ncr,
            site_code="SITE-NCR-B",
            name="Restricted Site B",
        )
        site_sup = HorillaUser.objects.create_user(
            username="site_sup", password="StrongPassword!123"
        )
        emp = Employee.objects.create(
            employee_user_id=site_sup,
            employee_first_name="Site",
            employee_last_name="Supervisor",
            email="sitesup@ragnar.test",
        )
        _ensure_work_info(emp, self.company)
        UserBranchScope.objects.create(
            user=site_sup,
            branch=self.branch_ncr,
            role_scope=UserBranchScope.ROLE_OPERATIONS,
            can_manage_all_sites=False,
        )
        UserSiteScope.objects.create(
            user=site_sup,
            client_site=self.site_ncr,
            access_level=UserSiteScope.ACCESS_OPERATE,
        )

        client = APIClient()
        client.force_authenticate(user=site_sup)
        self.assertEqual(client.get(f"/api/v1/sites/{self.site_ncr.id}/").status_code, 200)
        self.assertEqual(client.get(f"/api/v1/sites/{second_site.id}/").status_code, 403)

    def test_unscoped_user_cannot_read_clients_or_branches(self):
        client = APIClient()
        client.force_authenticate(user=self.unscoped_user)
        self.assertEqual(client.get("/api/v1/branches/").status_code, 403)
        self.assertEqual(client.get("/api/v1/clients/").status_code, 403)
