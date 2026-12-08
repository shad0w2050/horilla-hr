from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase

from base.models import Company
from employee.models import Employee, EmployeeWorkInformation
from horilla_auth.models import HorillaUser
from ragnar_compliance.models import SecurityLicense
from ragnar_compliance.services import verify_security_license
from ragnar_deployments.models import AttendanceReconciliation, DutySchedule
from ragnar_deployments.services import create_duty_schedule, reconcile_schedule_attendance
from ragnar_guards.models import SecurityRank
from ragnar_guards.services import register_guard_profile
from ragnar_org.models import Branch, ClientAccount, ClientSite, SecurityPost

from .models import PayrollLine, PayrollPeriod, PayrollProfile, StatutoryConfiguration
from .services import (
    compute_payroll_period,
    finalize_payroll_period,
    generate_bank_export_csv,
    mark_payroll_period_paid,
)

MANILA = ZoneInfo("Asia/Manila")



def _ensure_work_info(employee, company):
    wi, _ = EmployeeWorkInformation.objects.get_or_create(
        employee_id=employee,
        defaults={"company_id": company},
    )
    if getattr(wi, "company_id_id", getattr(getattr(wi, "company_id", None), "id", None)) != company.id:
        wi.company_id = company
        wi.save(update_fields=["company_id"])
    return wi

class RagnarPhilippinePayrollTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(company="Ragnar Security", hq=True)
        self.branch = Branch.objects.create(
            company=self.company, code="NCR", name="NCR", dole_region_code="NCR"
        )
        self.client_acc = ClientAccount.objects.create(
            company=self.company, branch=self.branch, client_code="CL1", name="Client 1"
        )
        self.site = ClientSite.objects.create(
            client_account=self.client_acc, branch=self.branch, site_code="S1", name="Site 1"
        )
        self.post = SecurityPost.objects.create(client_site=self.site, post_code="P1", name="Gate")
        self.rank = SecurityRank.objects.create(
            company=self.company, code="SG", name="Guard", rank_order=1, requires_lesp=True
        )
        self.fin_user = HorillaUser.objects.create_user(username="fin_mgr", password="Password!123")
        self.guard_user = HorillaUser.objects.create_user(username="g_pay", password="Password!123")
        emp = Employee.objects.create(
            employee_user_id=self.guard_user,
            employee_first_name="Maria",
            employee_last_name="Reyes",
            email="maria@ragnar.test",
        )
        _ensure_work_info(emp, self.company)
        self.guard = register_guard_profile(employee=emp, branch=self.branch, rank=self.rank)
        lic = SecurityLicense.objects.create(
            guard_profile=self.guard,
            license_number="LESP-PAY-1",
            issued_date=date(2025, 1, 1),
            expiry_date=date(2028, 1, 1),
        )
        verify_security_license(
            license_obj=lic,
            verification_status=SecurityLicense.VERIFY_VERIFIED,
            verified_by=self.fin_user,
        )

        # Reference effective-dated configurable statutory fixtures (approved_for_production=True)
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_SSS,
            code="SSS-REF-2026",
            name="Reference SSS Fixture",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={
                "brackets": [
                    {"min_comp": "0", "max_comp": "20000", "employee_share": "900.00", "employer_share": "1900.00"},
                    {"min_comp": "20000.01", "max_comp": None, "employee_share": "1350.00", "employer_share": "2850.00"},
                ]
            },
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_PHILHEALTH,
            code="PHIC-REF-2026",
            name="Reference PhilHealth Fixture",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"rate": "0.05", "salary_floor": "10000", "salary_ceiling": "100000", "employee_share_ratio": "0.5"},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_PAGIBIG,
            code="HDMF-REF-2026",
            name="Reference Pag-IBIG Fixture",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"salary_cap": "10000", "tiers": [{"max_comp": None, "employee_rate": "0.02"}], "employer_rate": "0.02"},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_BIR,
            code="BIR-REF-2026",
            name="Reference BIR Semi-Monthly Fixture",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={
                "brackets": [
                    {"min_income": "0", "max_income": "10417", "base_tax": "0", "excess_over": "0", "rate": "0"},
                    {"min_income": "10417.01", "max_income": "16666", "base_tax": "0", "excess_over": "10417", "rate": "0.15"},
                ]
            },
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_DOLE_WAGE,
            code="DOLE-NCR-REF-2026",
            name="Reference NCR Wage Fixture",
            dole_region_code="NCR",
            effective_from=date(2026, 1, 1),
            approved_for_production=True,
            rules_json={"daily_minimum_wage": "645.00"},
        )
        StatutoryConfiguration.objects.create(
            company=self.company,
            config_type=StatutoryConfiguration.TYPE_DOLE_PREMIUMS,
            code="DOLE-PREM-2026",
            name="DOLE Standard Multipliers",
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

        self.pay_profile = PayrollProfile.objects.create(
            guard_profile=self.guard,
            pay_basis=PayrollProfile.BASIS_DAILY,
            base_rate=Decimal("800.00"),
            daily_equivalent_divisor=Decimal("26.00"),
            dole_region_code="NCR",
            bank_name="BPI",
            bank_account_number="1234-5678-90",
            bank_account_holder="Maria Reyes",
        )

    def test_reference_payroll_computation_and_finalization_immutability(self):
        # 10 days of 8h regular day duty (800/day -> 8000 basic) + 2h approved OT on day 1 (250)
        for day_num in range(1, 11):
            duty_dt = date(2026, 6, day_num)
            sched = create_duty_schedule(
                guard_profile=self.guard,
                security_post=self.post,
                duty_date=duty_dt,
                start_time=time(8, 0),
                end_time=time(16, 0),
                is_overtime_authorized=(day_num == 1),
                created_by=self.fin_user,
            )
            clock_out_hr = 18 if day_num == 1 else 16
            reconcile_schedule_attendance(
                schedule=sched,
                clock_in=datetime(2026, 6, day_num, 8, 0, tzinfo=MANILA),
                clock_out=datetime(2026, 6, day_num, clock_out_hr, 0, tzinfo=MANILA),
                overtime_approved=(day_num == 1),
                approved_by=self.fin_user,
            )

        period = PayrollPeriod.objects.create(
            company=self.company,
            branch=self.branch,
            period_code="2026-06-A-NCR",
            period_start=date(2026, 6, 1),
            period_end=date(2026, 6, 15),
            pay_date=date(2026, 6, 20),
            cutoff_type=PayrollPeriod.CUTOFF_FIRST_HALF,
        )
        compute_payroll_period(period=period)
        line = period.lines.get(guard_profile=self.guard)

        # Monthly basis = 800 * 26 = 20,800.00
        # Basic: 10 * 800 = 8,000.00; OT: 2h * 100 * 1.25 = 250.00 -> Gross = 8,250.00
        self.assertEqual(line.basic_pay, Decimal("8000.00"))
        self.assertEqual(line.overtime_pay, Decimal("250.00"))
        self.assertEqual(line.gross_pay, Decimal("8250.00"))
        # SSS (20,800 -> 1350 * 0.5 = 675.00), PhilHealth (20,800*0.05*0.5*0.5 = 260.00), Pag-IBIG (10,000*0.02*0.5 = 100.00)
        self.assertEqual(line.sss_employee, Decimal("675.00"))
        self.assertEqual(line.philhealth_employee, Decimal("260.00"))
        self.assertEqual(line.pagibig_employee, Decimal("100.00"))
        self.assertEqual(line.withholding_tax, Decimal("0.00"))
        self.assertEqual(line.total_deductions, Decimal("1035.00"))
        self.assertEqual(line.net_pay, Decimal("7215.00"))

        # Finalize locks period and prevents silent modification or deletion
        finalize_payroll_period(period=period, finalized_by=self.fin_user)
        period.refresh_from_db()
        line.refresh_from_db()
        self.assertEqual(period.status, PayrollPeriod.STATUS_FINALIZED)
        self.assertTrue(line.is_locked)

        # Bank export CSV works once finalized
        bank_csv = generate_bank_export_csv(period)
        self.assertIn("7215.00", bank_csv)

        # Cannot revert finalized period back to draft
        period.status = PayrollPeriod.STATUS_DRAFT
        with self.assertRaises(ValidationError):
            period.clean()

        # Cannot silently mutate or delete locked line or finalized period
        line.net_pay = Decimal("99999.00")
        with self.assertRaises(ValidationError):
            line.save()
        with self.assertRaises(ProtectedError):
            line.delete()
        with self.assertRaises(ProtectedError):
            period.delete()

        # Paid status is terminal
        mark_payroll_period_paid(period=period, paid_by=self.fin_user, bank_export_reference="BPI-001")
        period.refresh_from_db()
        self.assertEqual(period.status, PayrollPeriod.STATUS_PAID)


    def test_regular_holiday_night_diff_mwe_and_subsequent_adjustment(self):
        from django.utils import timezone
        from .models import PayrollAdjustment

        # Configure guard as Minimum Wage Earner (tax exempt under TRAIN) with 800/day
        self.pay_profile.tax_exempt_minimum_wage = True
        self.pay_profile.de_minimis_allowance = Decimal("500.00")
        self.pay_profile.save()

        # Regular Holiday night shift: 22:00-06:00 (8h Regular Holiday + 8h Night Diff)
        sched = create_duty_schedule(
            guard_profile=self.guard,
            security_post=self.post,
            duty_date=date(2026, 6, 12),
            start_time=time(22, 0),
            end_time=time(6, 0),
            holiday_type=DutySchedule.HOLIDAY_REGULAR,
            created_by=self.fin_user,
        )
        reconcile_schedule_attendance(
            schedule=sched,
            clock_in=datetime(2026, 6, 12, 22, 0, tzinfo=MANILA),
            clock_out=datetime(2026, 6, 13, 6, 0, tzinfo=MANILA),
            approved_by=self.fin_user,
        )

        p1 = PayrollPeriod.objects.create(
            company=self.company,
            branch=self.branch,
            period_code="2026-06-A-HOL",
            period_start=date(2026, 6, 1),
            period_end=date(2026, 6, 15),
            pay_date=date(2026, 6, 20),
            cutoff_type=PayrollPeriod.CUTOFF_FIRST_HALF,
        )
        compute_payroll_period(period=p1)
        line1 = p1.lines.get(guard_profile=self.guard)

        # Holiday pay: 8h * 100 * 2.00 = 1600.00; Night Diff: 8h * 100 * 0.10 = 80.00; De minimis: 500.00
        self.assertEqual(line1.holiday_pay, Decimal("1600.00"))
        self.assertEqual(line1.night_diff_pay, Decimal("80.00"))
        self.assertEqual(line1.non_taxable_allowances, Decimal("500.00"))
        self.assertEqual(line1.gross_pay, Decimal("2180.00"))
        self.assertEqual(line1.withholding_tax, Decimal("0.00"))

        finalize_payroll_period(period=p1, finalized_by=self.fin_user)

        # Attempting to target finalized period p1 for adjustment is blocked
        bad_adj = PayrollAdjustment(
            guard_profile=self.guard,
            target_period=p1,
            adjustment_type=PayrollAdjustment.TYPE_RETRO_PAY,
            description="Illegal edit",
            amount=Decimal("200.00"),
        )
        with self.assertRaises(ValidationError):
            bad_adj.clean()

        # Correct way: file approved adjustment targeting open period p2 referencing source p1
        p2 = PayrollPeriod.objects.create(
            company=self.company,
            branch=self.branch,
            period_code="2026-06-B-HOL",
            period_start=date(2026, 6, 16),
            period_end=date(2026, 6, 30),
            pay_date=date(2026, 7, 5),
            cutoff_type=PayrollPeriod.CUTOFF_SECOND_HALF,
        )
        PayrollAdjustment.objects.create(
            guard_profile=self.guard,
            target_period=p2,
            source_period=p1,
            adjustment_type=PayrollAdjustment.TYPE_RETRO_PAY,
            description="Meal allowance retro",
            amount=Decimal("300.00"),
            approval_status=PayrollAdjustment.APPROVAL_APPROVED,
            approved_by=self.fin_user,
            approved_at=timezone.now(),
        )
        sched2 = create_duty_schedule(
            guard_profile=self.guard,
            security_post=self.post,
            duty_date=date(2026, 6, 18),
            start_time=time(8, 0),
            end_time=time(16, 0),
            created_by=self.fin_user,
        )
        reconcile_schedule_attendance(
            schedule=sched2,
            clock_in=datetime(2026, 6, 18, 8, 0, tzinfo=MANILA),
            clock_out=datetime(2026, 6, 18, 16, 0, tzinfo=MANILA),
            approved_by=self.fin_user,
        )
        compute_payroll_period(period=p2)
        line2 = p2.lines.get(guard_profile=self.guard)
        self.assertEqual(line2.adjustments_net, Decimal("300.00"))
        self.assertEqual(line2.gross_pay, Decimal("1600.00"))  # 800 basic + 500 de minimis + 300 retro
