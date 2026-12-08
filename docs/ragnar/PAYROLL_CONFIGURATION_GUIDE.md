# Philippine Payroll Configuration Guide

All statutory rates, brackets, wage floors, and premium multipliers in `ragnar_payroll_ph` are stored as effective-dated `StatutoryConfiguration` records. **Zero statutory rates are hardcoded.**

## Required Active Configuration Types
Before computing a `PayrollPeriod` for date `D`, ensure `approved_for_production=True` records cover `D` (`effective_from <= D <= effective_to` or `effective_to IS NULL`) for:
1. `sss`: `rules_json.brackets` (`min_comp`, `max_comp`, `employee_share`, `employer_share`).
2. `philhealth`: `rules_json` (`rate`, `salary_floor`, `salary_ceiling`, `employee_share_ratio`).
3. `pagibig`: `rules_json` (`salary_cap`, `tiers`, `employer_rate`).
4. `bir_withholding`: `rules_json.brackets` (`min_income`, `max_income`, `base_tax`, `excess_over`, `rate`).
5. `dole_wage_order`: per `dole_region_code` (e.g., `NCR`, `R-III`, `R-VII`), `rules_json.daily_minimum_wage`.
6. `dole_premiums`: `rules_json` (`overtime_regular_multiplier`, `night_diff_rate`, `rest_day_multiplier`, `regular_holiday_multiplier`, `special_holiday_multiplier`).

## Post-Finalization Corrections
Once a `PayrollPeriod` is `finalized` or `paid`, all `PayrollLine` records have `is_locked=True` and cannot be edited or deleted. File corrections as `PayrollAdjustment` rows targeting the next open `PayrollPeriod` with `source_period` referencing the finalized run.
