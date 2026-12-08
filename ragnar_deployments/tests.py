from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase

from base.models import Company
from employee.models import Employee, EmployeeWorkInformation
from horilla_auth.models import HorillaUser
from ragnar_compliance.models import SecurityLicense
from ragnar_compliance.services import verify_security_license
from ragnar_guards.models import GuardProfile, SecurityRank
from ragnar_guards.services import register_guard_profile, separate_guard
from ragnar_org.models import Branch, ClientAccount, ClientSite, SecurityPost

from .models import DeploymentHistory, DutySchedule
from .services import (
    assign_and_approve_reliever,
    compute_dole_time_breakdown,
    create_duty_schedule,
    create_guard_assignment,
    reconcile_schedule_attendance,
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

class RagnarDeploymentsAndScheduleTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(company="Ragnar Security", hq=True)
        self.branch = Branch.objects.create(company=self.company, code="NCR", name="NCR")
        self.client_acc = ClientAccount.objects.create(
            company=self.company, branch=self.branch, client_code="CL1", name="Client 1"
        )
        self.site = ClientSite.objects.create(
            client_account=self.client_acc, branch=self.branch, site_code="S1", name="Site 1"
        )
        self.post1 = SecurityPost.objects.create(
            client_site=self.site, post_code="P1", name="Gate 1"
        )
        self.post2 = SecurityPost.objects.create(
            client_site=self.site, post_code="P2", name="Gate 2"
        )
        self.rank = SecurityRank.objects.create(
            company=self.company, code="SG", name="Guard", rank_order=1, requires_lesp=True
        )
        self.ops_user = HorillaUser.objects.create_user(username="ops_mgr", password="Password!123")
        self.guard_user = HorillaUser.objects.create_user(username="g_dep1", password="Password!123")
        emp1 = Employee.objects.create(
            employee_user_id=self.guard_user,
            employee_first_name="Guard",
            employee_last_name="One",
            email="g1@ragnar.test",
        )
        _ensure_work_info(emp1, self.company)
        self.guard1 = register_guard_profile(employee=emp1, branch=self.branch, rank=self.rank)

        self.rel_user = HorillaUser.objects.create_user(username="g_rel", password="Password!123")
        emp2 = Employee.objects.create(
            employee_user_id=self.rel_user,
            employee_first_name="Reliever",
            employee_last_name="Two",
            email="g2@ragnar.test",
        )
        _ensure_work_info(emp2, self.company)
        self.guard2 = register_guard_profile(employee=emp2, branch=self.branch, rank=self.rank)

        for idx, g in enumerate((self.guard1, self.guard2), start=1):
            lic = SecurityLicense.objects.create(
                guard_profile=g,
                license_number=f"LESP-DEP-{idx}",
                issued_date=date(2025, 1, 1),
                expiry_date=date(2028, 1, 1),
            )
            verify_security_license(
                license_obj=lic,
                verification_status=SecurityLicense.VERIFY_VERIFIED,
                verified_by=self.ops_user,
            )

    def test_ineligible_and_separated_guards_cannot_be_assigned(self):
        # Guard without valid LESP (expired) cannot be assigned
        SecurityLicense.objects.filter(guard_profile=self.guard1).update(
            expiry_date=date(2025, 12, 31)
        )
        with self.assertRaises(ValidationError):
            create_guard_assignment(
                guard_profile=self.guard1,
                security_post=self.post1,
                start_date=date(2026, 6, 1),
                assigned_by=self.ops_user,
            )

        # Separated guard cannot be assigned
        separate_guard(
            profile=self.guard2,
            separation_status=GuardProfile.STATUS_RESIGNED,
            reason="Resigned",
            recorded_by=self.ops_user,
        )
        with self.assertRaises(ValidationError):
            create_guard_assignment(
                guard_profile=self.guard2,
                security_post=self.post1,
                start_date=date(2026, 6, 1),
                assigned_by=self.ops_user,
            )

    def test_double_booking_detection_and_reliever_workflow(self):
        assignment = create_guard_assignment(
            guard_profile=self.guard1,
            security_post=self.post1,
            start_date=date(2026, 6, 1),
            assigned_by=self.ops_user,
            auto_approve=True,
            approved_by=self.ops_user,
        )
        sched = create_duty_schedule(
            guard_profile=self.guard1,
            security_post=self.post1,
            duty_date=date(2026, 6, 10),
            start_time=time(18, 0),
            end_time=time(6, 0),
            assignment=assignment,
            created_by=self.ops_user,
        )
        # Overlapping overnight shift at another post is blocked
        with self.assertRaises(ValidationError):
            create_duty_schedule(
                guard_profile=self.guard1,
                security_post=self.post2,
                duty_date=date(2026, 6, 11),
                start_time=time(2, 0),
                end_time=time(10, 0),
                created_by=self.ops_user,
            )

        # Relief assignment swaps absent guard cleanly
        relief = assign_and_approve_reliever(
            absent_schedule=sched,
            reliever_guard=self.guard2,
            relief_reason="emergency",
            approved_by=self.ops_user,
        )
        sched.refresh_from_db()
        self.assertEqual(sched.schedule_status, DutySchedule.STATUS_RELIEVED)
        self.assertIsNotNone(relief.resulting_schedule)

        # Historical deployment records remain immutable
        hist = DeploymentHistory.objects.first()
        with self.assertRaises(ProtectedError):
            hist.delete()

    def test_dole_night_diff_and_overtime_reconciliation(self):
        sched_start = datetime(2026, 6, 10, 18, 0, tzinfo=MANILA)
        sched_end = datetime(2026, 6, 11, 2, 0, tzinfo=MANILA)
        clock_in = datetime(2026, 6, 10, 18, 0, tzinfo=MANILA)
        clock_out = datetime(2026, 6, 11, 4, 0, tzinfo=MANILA)

        res = compute_dole_time_breakdown(
            clock_in=clock_in,
            clock_out=clock_out,
            scheduled_start=sched_start,
            scheduled_end=sched_end,
            is_rest_day=False,
            holiday_type=DutySchedule.HOLIDAY_NONE,
            overtime_approved=True,
        )
        self.assertEqual(res.regular_minutes, 480)       # 18:00-02:00 = 8 hrs
        self.assertEqual(res.night_diff_minutes, 240)    # 22:00-02:00 = 4 hrs
        self.assertEqual(res.overtime_minutes, 120)      # 02:00-04:00 = 2 hrs
        self.assertEqual(res.night_diff_ot_minutes, 120) # 02:00-04:00 is inside 22:00-06:00
