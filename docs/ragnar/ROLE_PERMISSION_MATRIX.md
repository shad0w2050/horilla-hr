# Role & Branch/Site Permission Matrix (Phase 1)

| Role / Scope | Branches | Clients / Sites / Posts | Guard Registry & History | Confidential Docs (`PersonnelDocumentRecord`) | Verify Docs |
|---|---|---|---|---|---|
| **Superuser** | Full (Company) | Full (Company) | Full (Company) | Full (Company) | Yes (except self) |
| **HR (`role_scope='hr'`)** | Assigned branches only | Denied on Client/Site/Post operational mutation | Read/Create/Transfer/Separate in assigned branches | Read/Upload in assigned branches | Yes (except self) |
| **Operations (`role_scope='operations'`)** | Assigned branches only | Assigned branches & `UserSiteScope` sites | Read-only in assigned branches | Denied (HR-only) | No |
| **Finance (`role_scope='finance'`)** | Assigned branches only | Read Client/Site billing/scope in assigned branches | Denied (via `ragnar_guards` HR/Ops scopes) | Denied | No |
| **Management (`role_scope='management'`)** | Assigned branches only | Read/Manage in assigned branches | Read/Manage in assigned branches | Read in assigned branches | Yes (except self) |
| **Employee / Guard (ESS)** | Denied | Denied | Read **own** `GuardProfile` & `PersonnelHistory` only | Read/Upload **own** documents only | **Never (blocked)** |

*Security Note:* Unauthorized object lookups outside the caller's branch or site scope return `HTTP 403 Forbidden` regardless of whether the target primary key exists, preventing ID enumeration / existence oracles.
