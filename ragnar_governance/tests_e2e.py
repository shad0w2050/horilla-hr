"""End-to-end API workflow test from Organization -> Guard -> Compliance -> Deployment -> Payroll -> Reports."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from base.models import Company
from employee.models import Employee, EmployeeWorkInformation
from horilla_auth.models import HorillaUser
from ragnar_org.models import Branch, UserBranchScope
from ragnar_payroll_ph.models import PayrollProfile, StatutoryConfiguration



def _ensure_work_info(employee, company):
    wi, _ = EmployeeWorkInformation.objects.get_or_create(
        employee_id=employee,
        defaults={"company_id": company},
    )
    if getattr(wi, "company_id_id", getattr(getattr(wi, "company_id", None), "id", None)) != company.id:
        wi.company_id = company
        wi.save(update_fields=["company_id"])
    return wi

class RagnarEndToEndWorkflowTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(company="Ragnar Security Group", hq=True)
        self.branch = Branch.objects.create(
            company=self.company, code="NCR", name="NCR Branch", dole_region_code="NCR"
        )
        self.admin = HorillaUser.objects.create_superuser(
            username="ragnar_e2e_admin",
            email="admin@ragnar.test",
            password="StrongPassword!123",
        )
        admin_emp = Employee.objects.create(
            employee_user_id=self.admin,
            employee_first_name="Admin",
            employee_last_name="Ragnar",
            email="admin@ragnar.test",
        )
        _ensure_work_info(admin_emp, self.company)

        self.guard_user = HorillaUser.objects.create_user(
            username="e2e_guard", password="StrongPassword!123"
        )
        self.guard_emp = Employee.objects.create(
            employee_user_id=self.guard_user,
            employee_first_name="Carlos",
            employee_last_name="Mendoza",
            email="carlos@ragnar.test",
        )
        _ensure_work_info(self.guard_emp, self.company)

        # Seed required approved statutory configs
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_SSS,
            code="E2E-SSS",
            name="E2E SSS",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"brackets": [{"min_comp": "0", "max_comp": None, "employee_share": "900", "employer_share": "1900"}]},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_PHILHEALTH,
            code="E2E-PHIC",
            name="E2E PHIC",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"rate": "0.05", "salary_floor": "10000", "salary_ceiling": "100000", "employee_share_ratio": "0.5"},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_PAGIBIG,
            code="E2E-HDMF",
            name="E2E HDMF",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"salary_cap": "10000", "tiers": [{"max_comp": None, "employee_rate": "0.02"}], "employer_rate": "0.02"},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_BIR,
            code="E2E-BIR",
            name="E2E BIR",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"brackets": [{"min_income": "0", "max_income": None, "base_tax": "0", "excess_over": "0", "rate": "0"}]},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_DOLE_WAGE,
            code="E2E-WAGE-NCR",
            name="E2E Wage",
            dole_region_code="NCR",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"daily_minimum_wage": "645.00"},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_DOLE_PREMIUMS,
            code="E2E-PREM",
            name="E2E Premiums",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={
                "overtime_regular_multiplier": "1.25",
                "night_diff_rate": "0.10",
                "rest_day_multiplier": "1.30",
                "regular_holiday_multiplier": "2.00",
                "special_holiday_multiplier": "1.30",
            },
        )

    def test_full_api_lifecycle(self):
        api = APIClient()
        api.force_authenticate(user=self.admin)

        # 1. Create Client -> Site -> Post -> Rank -> Guard
        c_res = api.post(
            "/api/v1/clients/",
            {"company": self.company.id, "branch": self.branch.id, "client_code": "ACME", "name": "Acme Corp"},
            format="json",
        )
        self.assertEqual(c_res.status_code, 201)
        s_res = api.post(
            "/api/v1/sites/",
            {"client_account": c_res.data["id"], "branch": self.branch.id, "site_code": "ACME-HQ", "name": "Acme HQ"},
            format="json",
        )
        self.assertEqual(s_res.status_code, 201)
        p_res = api.post(
            "/api/v1/posts/",
            {"client_site": s_res.data["id"], "post_code": "MAIN-1", "name": "Main Gate"},
            format="json",
        )
        self.assertEqual(p_res.status_code, 201)
        r_res = api.post(
            "/api/v1/ranks/",
            {"company": self.company.id, "code": "SG", "name": "Security Guard", "rank_order": 1, "requires_lesp": True},
            format="json",
        )
        self.assertEqual(r_res.status_code, 201)
        g_res = api.post(
            "/api/v1/personnel/",
            {"employee": self.guard_emp.id, "branch": self.branch.id, "rank": r_res.data["id"], "hire_date": "2026-06-01"},
            format="json",
        )
        self.assertEqual(g_res.status_code, 201)
        guard_id = g_res.data["id"]

        # 2. License + Verify
        lic_res = api.post(
            "/api/v1/licenses/",
            {"guard_profile": guard_id, "license_number": "LESP-E2E-1", "issued_date": "2026-01-01", "expiry_date": "2028-01-01"},
            format="json",
        )
        self.assertEqual(lic_res.status_code, 201)
        self.assertEqual(
            api.post(f"/api/v1/licenses/{lic_res.data['id']}/verify/", {"verification_status": "verified"}, format="json").status_code,
            200,
        )

        # 3. Assign -> Approve -> Schedule -> Biometric Import
        assign_res = api.post(
            "/api/v1/assignments/",
            {"guard_profile": guard_id, "security_post": p_res.data["id"], "start_date": "2026-06-01"},
            format="json",
        )
        self.assertEqual(assign_res.status_code, 201)
        self.assertEqual(
            api.post(f"/api/v1/assignments/{assign_res.data['id']}/approve/", {}, format="json").status_code,
            200,
        )
        sched_res = api.post(
            "/api/v1/schedules/",
            {
                "guard_profile": guard_id,
                "security_post": p_res.data["id"],
                "assignment": assign_res.data["id"],
                "duty_date": "2026-06-10",
                "start_time": "08:00:00",
                "end_time": "16:00:00",
            },
            format="json",
        )
        self.assertEqual(sched_res.status_code, 201)
        bio_res = api.post(
            "/api/v1/attendance-reconciliation/biometric-import/",
            {
                "records": [
                    {
                        "duty_schedule": sched_res.data["id"],
                        "clock_in": "2026-06-10T08:00:00+08:00",
                        "clock_out": "2026-06-10T16:00:00+08:00",
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(bio_res.status_code, 200)
        self.assertEqual(bio_res.data["results"][0]["status"], "reconciled")

        # 4. Payroll Profile -> Period -> Compute -> Finalize -> Reports
        api.post(
            "/api/v1/payroll-ph/profiles/",
            {"guard_profile": guard_id, "pay_basis": "daily", "base_rate": "800.00", "dole_region_code": "NCR"},
            format="json",
        )
        per_res = api.post(
            "/api/v1/payroll-ph/periods/",
            {
                "company": self.company.id,
                "branch": self.branch.id,
                "period_code": "E2E-2026-06-A",
                "period_start": "2026-06-01",
                "period_end": "2026-06-15",
                "pay_date": "2026-06-20",
                "cutoff_type": "first_half",
            },
            format="json",
        )
        self.assertEqual(per_res.status_code, 201)
        pid = per_res.data["id"]
        self.assertEqual(api.post(f"/api/v1/payroll-ph/periods/{pid}/compute/", {}, format="json").status_code, 200)
        self.assertEqual(api.post(f"/api/v1/payroll-ph/periods/{pid}/finalize/", {}, format="json").status_code, 200)

        # 5. Executive Analytics & Reports
        self.assertEqual(api.get("/api/v1/analytics/executive/").status_code, 200)
        self.assertEqual(api.get("/api/v1/reports/deployments/").status_code, 200)
        self.assertEqual(api.get("/api/v1/reports/payroll/").status_code, 200)
