# User Administration & Workspace Guide

1. **Create User & Authoritative Employee:** Create `HorillaUser` and linked `Employee` + `EmployeeWorkInformation` in Horilla HR.
2. **Assign Branch Scope (`UserBranchScope`):** Grant `hr`, `operations`, `finance`, or `management` role scope per `Branch`. Set `can_manage_all_sites=False` and add `UserSiteScope` rows to restrict field supervisors to specific `ClientSite` locations.
3. **Register Guard Profile:** Use `/api/v1/personnel/` to create a `GuardProfile` (auto-allocates immutable `RSG-<BRANCH>-<YEAR>-<SEQ>`).
4. **Enroll Privileged MFA:** Privileged users enroll via `/api/v1/mfa/status/` (`POST`) and verify via `/api/v1/mfa/verify/` before accessing operational/payroll endpoints when `RAGNAR_ENFORCE_PRIVILEGED_MFA=1`.
5. **Dedicated Workspaces:** Available at `/ragnar/workspaces/hr/`, `/ragnar/workspaces/operations/`, `/ragnar/workspaces/finance/`, `/ragnar/workspaces/management/`, and `/ragnar/workspaces/employee/`.
