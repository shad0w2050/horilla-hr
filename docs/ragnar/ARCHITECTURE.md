# Ragnar Security Workforce Management System - Architecture

## Core Design Principles
1. **Single Authoritative Employee Record:** `ragnar_guards.GuardProfile` links `OneToOneField` to `employee.Employee` (`on_delete=models.PROTECT`), preventing duplicate employee or payroll entities.
2. **Clean Separation from Upstream Horilla:** All Ragnar models, services, APIs, and migrations reside in independent Django apps (`ragnar_org`, `ragnar_guards`, and subsequent `ragnar_deployments`, `ragnar_payroll_ph`, `ragnar_governance`), registered via `horilla/settings/local_settings.py` and mounted under `/api/v1/` in `horilla_api/urls.py`.
3. **Legal Company vs. Operational Branch:** `base.Company` remains the legal tenant boundary (`HorillaCompanyManager`), while `ragnar_org.Branch` + `UserBranchScope` + `UserSiteScope` enforce branch- and site-level access control.
4. **Immutable Historical Records:** `GuardProfile`, `PersonnelHistory`, and historical deployment/payroll records reject hard deletion (`ProtectedError`) and log all mutations through `django-auditlog`.
5. **Atomic Transactions:** Personnel number sequence allocation (`PersonnelNumberSequence`), guard registration, branch transfers, and separations execute inside `@transaction.atomic` with row-level locking (`select_for_update()`).
