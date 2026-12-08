"""Decimal-precision Philippine Payroll computation, finalization, register & bank export."""

import csv
import io
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from ragnar_deployments.models import AttendanceReconciliation

from .models import (
    PayrollAdjustment,
    PayrollLine,
    PayrollPeriod,
    PayrollProfile,
    StatutoryConfiguration,
)

TWO_PLACES = Decimal("0.01")


def q2(value) -> Decimal:
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def resolve_statutory_config(
    *,
    company_id: int,
    config_type: str,
    as_of_date: date,
    dole_region_code: str = "",
    require_approved: bool = True,
) -> StatutoryConfiguration:
    """Resolve effective-dated StatutoryConfiguration without hardcoded fallback rates."""
    qs = StatutoryConfiguration.objects.filter(
        company_id=company_id,
        config_type=config_type,
        is_active=True,
        effective_from__lte=as_of_date,
    ).filter(Q(effective_to__isnull=True) | Q(effective_to__gte=as_of_date))

    if require_approved:
        qs = qs.filter(approved_for_production=True)

    if dole_region_code:
        regional = qs.filter(dole_region_code=dole_region_code).order_by("-effective_from").first()
        if regional:
            return regional

    cfg = qs.filter(dole_region_code="").order_by("-effective_from").first() or qs.order_by("-effective_from").first()
    if not cfg:
        raise ValidationError(
            f"Missing active {'production-approved ' if require_approved else ''}"
            f"StatutoryConfiguration for '{config_type}' as of {as_of_date}."
        )
    return cfg


def compute_sss_from_rules(monthly_comp: Decimal, rules: dict):
    brackets = rules.get("brackets", [])
    if not brackets:
        raise ValidationError("SSS configuration 'brackets' is missing.")
    for row in brackets:
        low = Decimal(str(row["min_comp"]))
        high = Decimal(str(row["max_comp"])) if row.get("max_comp") is not None else None
        if monthly_comp >= low and (high is None or monthly_comp <= high):
            return q2(row["employee_share"]), q2(row["employer_share"])
    last = brackets[-1]
    return q2(last["employee_share"]), q2(last["employer_share"])


def compute_philhealth_from_rules(monthly_basic: Decimal, rules: dict):
    rate = Decimal(str(rules["rate"]))  # e.g. 0.05
    floor = Decimal(str(rules["salary_floor"]))
    ceiling = Decimal(str(rules["salary_ceiling"]))
    ee_ratio = Decimal(str(rules.get("employee_share_ratio", "0.5")))
    base = max(floor, min(monthly_basic, ceiling))
    total = q2(base * rate)
    ee = q2(total * ee_ratio)
    er = q2(total - ee)
    return ee, er


def compute_pagibig_from_rules(monthly_comp: Decimal, rules: dict):
    cap = Decimal(str(rules["salary_cap"]))
    base = min(monthly_comp, cap)
    tiers = rules.get("tiers", [])
    ee_rate = Decimal("0.02")
    for tier in tiers:
        max_c = Decimal(str(tier["max_comp"])) if tier.get("max_comp") is not None else None
        if max_c is None or monthly_comp <= max_c:
            ee_rate = Decimal(str(tier["employee_rate"]))
            break
    er_rate = Decimal(str(rules.get("employer_rate", "0.02")))
    return q2(base * ee_rate), q2(base * er_rate)


def compute_bir_withholding_from_rules(taxable_income: Decimal, rules: dict) -> Decimal:
    brackets = rules.get("brackets", [])
    if not brackets:
        raise ValidationError("BIR configuration 'brackets' is missing.")
    for row in brackets:
        low = Decimal(str(row["min_income"]))
        high = Decimal(str(row["max_income"])) if row.get("max_income") is not None else None
        if taxable_income >= low and (high is None or taxable_income <= high):
            fixed = Decimal(str(row["base_tax"]))
            excess_over = Decimal(str(row["excess_over"]))
            rate = Decimal(str(row["rate"]))
            tax = fixed + ((taxable_income - excess_over) * rate)
            return max(Decimal("0.00"), q2(tax))
    return Decimal("0.00")


@transaction.atomic
def compute_payroll_period(
    *,
    period: PayrollPeriod,
    require_approved_configs: bool = True,
) -> PayrollPeriod:
    """Compute Philippine payroll lines from reconciled DOLE attendance + configurable statutory rules."""
    period = PayrollPeriod.objects.select_for_update().get(pk=period.pk)
    if period.status in PayrollPeriod.LOCKED_STATUSES:
        raise ValidationError("Cannot recompute a finalized or paid payroll period.")

    as_of = period.period_end
    company_id = period.company_id

    sss_cfg = resolve_statutory_config(
        company_id=company_id,
        config_type=StatutoryConfiguration.TYPE_SSS,
        as_of_date=as_of,
        require_approved=require_approved_configs,
    )
    phic_cfg = resolve_statutory_config(
        company_id=company_id,
        config_type=StatutoryConfiguration.TYPE_PHILHEALTH,
        as_of_date=as_of,
        require_approved=require_approved_configs,
    )
    hdmf_cfg = resolve_statutory_config(
        company_id=company_id,
        config_type=StatutoryConfiguration.TYPE_PAGIBIG,
        as_of_date=as_of,
        require_approved=require_approved_configs,
    )
    bir_cfg = resolve_statutory_config(
        company_id=company_id,
        config_type=StatutoryConfiguration.TYPE_BIR,
        as_of_date=as_of,
        require_approved=require_approved_configs,
    )
    prem_cfg = resolve_statutory_config(
        company_id=company_id,
        config_type=StatutoryConfiguration.TYPE_DOLE_PREMIUMS,
        as_of_date=as_of,
        require_approved=require_approved_configs,
    )
    prem = prem_cfg.rules_json

    profiles_qs = PayrollProfile.objects.select_related(
        "guard_profile", "guard_profile__branch", "guard_profile__employee"
    ).filter(guard_profile__branch__company_id=company_id, is_active=True)
    if period.branch_id:
        profiles_qs = profiles_qs.filter(guard_profile__branch_id=period.branch_id)

    # Clear draft/computed unlocked lines before regeneration
    period.lines.filter(is_locked=False).delete()

    ot_mult = Decimal(str(prem["overtime_regular_multiplier"]))
    nd_rate = Decimal(str(prem["night_diff_rate"]))
    rd_mult = Decimal(str(prem["rest_day_multiplier"]))
    rh_mult = Decimal(str(prem["regular_holiday_multiplier"]))
    sh_mult = Decimal(str(prem["special_holiday_multiplier"]))

    for prof in profiles_qs:
        guard = prof.guard_profile
        recs = AttendanceReconciliation.objects.filter(
            guard_profile=guard,
            attendance_date__gte=period.period_start,
            attendance_date__lte=period.period_end,
            reconciled_status=AttendanceReconciliation.STATUS_RECONCILED,
        )
        if not recs.exists():
            continue

        # Convert base rate into daily and hourly rates using Decimal
        if prof.pay_basis == PayrollProfile.BASIS_DAILY:
            daily_rate = prof.base_rate
            monthly_basis = q2(daily_rate * prof.daily_equivalent_divisor)
        else:
            monthly_basis = prof.base_rate
            daily_rate = q2(monthly_basis / prof.daily_equivalent_divisor)

        hourly_rate = (daily_rate / Decimal("8")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

        # Optional DOLE regional wage order check
        region_code = prof.dole_region_code or guard.branch.dole_region_code
        wage_cfg = resolve_statutory_config(
            company_id=company_id,
            config_type=StatutoryConfiguration.TYPE_DOLE_WAGE,
            as_of_date=as_of,
            dole_region_code=region_code,
            require_approved=require_approved_configs,
        )
        min_daily = Decimal(str(wage_cfg.rules_json["daily_minimum_wage"]))
        if daily_rate < min_daily:
            raise ValidationError(
                f"Guard {guard.personnel_number} daily rate ({daily_rate}) is below DOLE wage order minimum ({min_daily}) for '{region_code}'."
            )

        reg_mins = sum(r.regular_minutes for r in recs)
        nd_mins = sum(r.night_diff_minutes for r in recs)
        ot_mins = sum(r.overtime_minutes for r in recs)
        nd_ot_mins = sum(r.night_diff_ot_minutes for r in recs)
        rd_mins = sum(r.rest_day_minutes for r in recs)
        rh_mins = sum(r.regular_holiday_minutes for r in recs)
        sh_mins = sum(r.special_holiday_minutes for r in recs)

        reg_hrs = Decimal(reg_mins) / Decimal("60")
        nd_hrs = Decimal(nd_mins) / Decimal("60")
        ot_hrs = Decimal(ot_mins) / Decimal("60")
        nd_ot_hrs = Decimal(nd_ot_mins) / Decimal("60")
        rd_hrs = Decimal(rd_mins) / Decimal("60")
        rh_hrs = Decimal(rh_mins) / Decimal("60")
        sh_hrs = Decimal(sh_mins) / Decimal("60")

        basic_pay = q2(reg_hrs * hourly_rate)
        overtime_pay = q2(ot_hrs * hourly_rate * ot_mult)
        night_diff_pay = q2(
            (nd_hrs * hourly_rate * nd_rate)
            + (nd_ot_hrs * hourly_rate * ot_mult * nd_rate)
        )
        rest_day_pay = q2(rd_hrs * hourly_rate * rd_mult)
        holiday_pay = q2((rh_hrs * hourly_rate * rh_mult) + (sh_hrs * hourly_rate * sh_mult))

        days_worked = q2(Decimal(reg_mins + rd_mins + rh_mins + sh_mins) / Decimal("480"))

        # Approved adjustments for this period
        adjs = PayrollAdjustment.objects.filter(
            guard_profile=guard,
            target_period=period,
            approval_status=PayrollAdjustment.APPROVAL_APPROVED,
        )
        adj_earnings = Decimal("0.00")
        adj_deductions = Decimal("0.00")
        adj_taxable_delta = Decimal("0.00")
        for adj in adjs:
            if adj.adjustment_type == PayrollAdjustment.TYPE_DEDUCTION:
                adj_deductions += abs(adj.amount)
            else:
                adj_earnings += adj.amount
                if adj.is_taxable:
                    adj_taxable_delta += adj.amount

        taxable_allow = prof.other_taxable_allowance
        non_taxable_allow = prof.de_minimis_allowance
        gross_pay = q2(
            basic_pay
            + overtime_pay
            + night_diff_pay
            + holiday_pay
            + rest_day_pay
            + taxable_allow
            + non_taxable_allow
            + adj_earnings
        )

        # Semi-monthly split factor: statutory contributions normally deducted per policy (0.5 on semi-monthly)
        factor = Decimal("0.5") if period.cutoff_type in {
            PayrollPeriod.CUTOFF_FIRST_HALF,
            PayrollPeriod.CUTOFF_SECOND_HALF,
        } else Decimal("1.0")

        sss_ee_m, sss_er_m = compute_sss_from_rules(monthly_basis, sss_cfg.rules_json)
        phic_ee_m, phic_er_m = compute_philhealth_from_rules(monthly_basis, phic_cfg.rules_json)
        hdmf_ee_m, hdmf_er_m = compute_pagibig_from_rules(monthly_basis, hdmf_cfg.rules_json)

        sss_ee = q2(sss_ee_m * factor)
        sss_er = q2(sss_er_m * factor)
        phic_ee = q2(phic_ee_m * factor)
        phic_er = q2(phic_er_m * factor)
        hdmf_ee = q2(hdmf_ee_m * factor)
        hdmf_er = q2(hdmf_er_m * factor)

        statutory_ee_total = sss_ee + phic_ee + hdmf_ee
        taxable_income = max(
            Decimal("0.00"),
            q2((gross_pay - non_taxable_allow - statutory_ee_total) + (adj_taxable_delta - adj_earnings)),
        )
        withholding_tax = (
            Decimal("0.00")
            if prof.tax_exempt_minimum_wage
            else compute_bir_withholding_from_rules(taxable_income, bir_cfg.rules_json)
        )

        total_deductions = q2(statutory_ee_total + withholding_tax + adj_deductions)
        net_pay = q2(gross_pay - total_deductions)

        PayrollLine.objects.create(
            payroll_period=period,
            payroll_profile=prof,
            guard_profile=guard,
            days_worked=days_worked,
            basic_pay=basic_pay,
            overtime_pay=overtime_pay,
            night_diff_pay=night_diff_pay,
            holiday_pay=holiday_pay,
            rest_day_pay=rest_day_pay,
            taxable_allowances=taxable_allow,
            non_taxable_allowances=non_taxable_allow,
            adjustments_net=q2(adj_earnings - adj_deductions),
            gross_pay=gross_pay,
            sss_employee=sss_ee,
            sss_employer=sss_er,
            philhealth_employee=phic_ee,
            philhealth_employer=phic_er,
            pagibig_employee=hdmf_ee,
            pagibig_employer=hdmf_er,
            taxable_income=taxable_income,
            withholding_tax=withholding_tax,
            other_deductions=q2(adj_deductions),
            total_deductions=total_deductions,
            net_pay=net_pay,
            computation_breakdown={
                "hourly_rate": str(hourly_rate),
                "daily_rate": str(daily_rate),
                "minutes": {
                    "regular": reg_mins,
                    "night_diff": nd_mins,
                    "overtime": ot_mins,
                    "night_diff_ot": nd_ot_mins,
                    "rest_day": rd_mins,
                    "regular_holiday": rh_mins,
                    "special_holiday": sh_mins,
                },
                "config_codes": {
                    "sss": sss_cfg.code,
                    "philhealth": phic_cfg.code,
                    "pagibig": hdmf_cfg.code,
                    "bir": bir_cfg.code,
                    "wage_order": wage_cfg.code,
                    "dole_premiums": prem_cfg.code,
                },
            },
        )

    period.status = PayrollPeriod.STATUS_COMPUTED
    period.save()
    return period


@transaction.atomic
def finalize_payroll_period(*, period: PayrollPeriod, finalized_by) -> PayrollPeriod:
    """Lock a reviewed payroll period and all its lines irreversibly."""
    period = PayrollPeriod.objects.select_for_update().get(pk=period.pk)
    if period.status == PayrollPeriod.STATUS_COMPUTED:
        period.status = PayrollPeriod.STATUS_REVIEWED
        period.save()
    if period.status != PayrollPeriod.STATUS_REVIEWED:
        raise ValidationError("Only computed or reviewed payroll periods can be finalized.")
    if not period.lines.exists():
        raise ValidationError("Cannot finalize an empty payroll period.")

    period.lines.update(is_locked=True)
    period.status = PayrollPeriod.STATUS_FINALIZED
    period.finalized_by = finalized_by
    period.finalized_at = timezone.now()
    period.save()
    return period


@transaction.atomic
def mark_payroll_period_paid(
    *, period: PayrollPeriod, paid_by, bank_export_reference: str = ""
) -> PayrollPeriod:
    period = PayrollPeriod.objects.select_for_update().get(pk=period.pk)
    if period.status != PayrollPeriod.STATUS_FINALIZED:
        raise ValidationError("Only finalized payroll periods can be marked paid.")
    period.status = PayrollPeriod.STATUS_PAID
    period.paid_by = paid_by
    period.paid_at = timezone.now()
    period.bank_export_reference = bank_export_reference
    period.save()
    return period


def generate_payroll_register_csv(period: PayrollPeriod) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Personnel Number",
            "Employee Name",
            "Branch",
            "Days Worked",
            "Basic Pay",
            "Overtime Pay",
            "Night Diff Pay",
            "Holiday Pay",
            "Rest Day Pay",
            "Allowances",
            "Gross Pay",
            "SSS EE",
            "PhilHealth EE",
            "Pag-IBIG EE",
            "Withholding Tax",
            "Other Deductions",
            "Total Deductions",
            "Net Pay",
        ]
    )
    for line in period.lines.select_related(
        "guard_profile", "guard_profile__employee", "guard_profile__branch"
    ):
        writer.writerow(
            [
                line.guard_profile.personnel_number,
                line.guard_profile.employee.get_full_name(),
                line.guard_profile.branch.code,
                str(line.days_worked),
                str(line.basic_pay),
                str(line.overtime_pay),
                str(line.night_diff_pay),
                str(line.holiday_pay),
                str(line.rest_day_pay),
                str(line.taxable_allowances + line.non_taxable_allowances),
                str(line.gross_pay),
                str(line.sss_employee),
                str(line.philhealth_employee),
                str(line.pagibig_employee),
                str(line.withholding_tax),
                str(line.other_deductions),
                str(line.total_deductions),
                str(line.net_pay),
            ]
        )
    return buf.getvalue()


def generate_bank_export_csv(period: PayrollPeriod) -> str:
    if period.status not in PayrollPeriod.LOCKED_STATUSES:
        raise ValidationError("Bank disbursement export is only permitted for finalized or paid periods.")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Personnel Number",
            "Account Holder",
            "Bank Name",
            "Account Number",
            "Net Pay",
            "Currency",
            "Period Code",
        ]
    )
    for line in period.lines.select_related("payroll_profile", "guard_profile"):
        prof = line.payroll_profile
        writer.writerow(
            [
                line.guard_profile.personnel_number,
                prof.bank_account_holder or line.guard_profile.employee.get_full_name(),
                prof.bank_name,
                prof.bank_account_number,
                str(line.net_pay),
                "PHP",
                period.period_code,
            ]
        )
    return buf.getvalue()
