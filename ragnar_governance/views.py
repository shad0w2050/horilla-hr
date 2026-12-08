import os

from django.conf import settings
from django.http import FileResponse, HttpResponseForbidden
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from horilla_api.api_methods.base.pagination import HorillaPageNumberPagination
from horilla_documents.models import Document
from ragnar_guards.models import PersonnelDocumentRecord
from ragnar_org.permissions import assert_branch_access, get_allowed_branch_ids

from .mfa import build_otpauth_uri, generate_totp_secret, verify_totp
from .models import AuditEvent, DisciplinaryCase, GuardEvaluation, PrivilegedMFADevice
from .serializers import (
    AuditEventSerializer,
    DisciplinaryCaseSerializer,
    GuardEvaluationSerializer,
)
from .services import (
    get_compliance_analytics,
    get_finance_analytics,
    get_hr_analytics,
    get_operations_analytics,
    log_audit_event,
    user_requires_privileged_mfa,
    verify_user_mfa_code,
)


class GuardEvaluationAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = get_allowed_branch_ids(request.user, role_scopes=["hr", "operations", "management"])
        qs = GuardEvaluation.objects.select_related("guard_profile").all()
        if allowed is None:
            pass
        elif allowed:
            qs = qs.filter(guard_profile__branch_id__in=allowed)
        else:
            qs = qs.filter(guard_profile__employee__employee_user_id=request.user)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(GuardEvaluationSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_governance.add_guardevaluation")):
            raise PermissionDenied("Insufficient permissions to create guard evaluation.")
        serializer = GuardEvaluationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["guard_profile"].branch_id,
            role_scopes=["hr", "operations", "management"],
        )
        obj = serializer.save()
        return Response(GuardEvaluationSerializer(obj).data, status=status.HTTP_201_CREATED)


class DisciplinaryCaseAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = get_allowed_branch_ids(request.user, role_scopes=["hr", "management"])
        if allowed is not None and not allowed:
            raise PermissionDenied("HR or management scope required for disciplinary records.")
        qs = DisciplinaryCase.objects.select_related("guard_profile", "client_site").all()
        if allowed is not None:
            qs = qs.filter(guard_profile__branch_id__in=allowed)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(DisciplinaryCaseSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_governance.add_disciplinarycase")):
            raise PermissionDenied("Insufficient permissions to create disciplinary case.")
        serializer = DisciplinaryCaseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        guard = serializer.validated_data["guard_profile"]
        assert_branch_access(request.user, guard.branch_id, role_scopes=["hr", "management"])
        obj = serializer.save()
        log_audit_event(
            actor=request.user,
            branch=guard.branch,
            event_category=AuditEvent.CAT_DISCIPLINE,
            action="disciplinary_case_created",
            target_model="DisciplinaryCase",
            target_id=obj.id,
        )
        return Response(DisciplinaryCaseSerializer(obj).data, status=status.HTTP_201_CREATED)


class AnalyticsDashboardAPIView(APIView):
    """Role-separated analytics endpoints (hr, operations, finance, compliance, executive)."""

    permission_classes = [IsAuthenticated]
    dashboard_kind = "executive"

    def get(self, request):
        kind = self.dashboard_kind
        if kind == "hr":
            if not (request.user.is_superuser or get_allowed_branch_ids(request.user, ["hr", "management"])):
                raise PermissionDenied("HR or management role required.")
            return Response(get_hr_analytics(request.user))
        if kind == "operations":
            if not (request.user.is_superuser or get_allowed_branch_ids(request.user, ["operations", "management"])):
                raise PermissionDenied("Operations or management role required.")
            return Response(get_operations_analytics(request.user))
        if kind == "finance":
            if not (request.user.is_superuser or get_allowed_branch_ids(request.user, ["finance", "management"])):
                raise PermissionDenied("Finance or management role required.")
            return Response(get_finance_analytics(request.user))
        if kind == "compliance":
            if not (request.user.is_superuser or get_allowed_branch_ids(request.user, ["hr", "operations", "management"])):
                raise PermissionDenied("Compliance access requires HR, Operations, or Management scope.")
            return Response(get_compliance_analytics(request.user))
        if kind == "executive":
            if not (request.user.is_superuser or get_allowed_branch_ids(request.user, ["management"])):
                raise PermissionDenied("Executive management scope required.")
            return Response(
                {
                    "hr": get_hr_analytics(request.user),
                    "operations": get_operations_analytics(request.user),
                    "compliance": get_compliance_analytics(request.user),
                    "finance": get_finance_analytics(request.user),
                }
            )
        return Response({"error": "Unsupported dashboard."}, status=status.HTTP_400_BAD_REQUEST)


class AuditEventAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = get_allowed_branch_ids(request.user, role_scopes=["management"])
        if allowed is not None and not allowed:
            raise PermissionDenied("Management scope required to query audit events.")
        qs = AuditEvent.objects.all()
        if allowed is not None:
            qs = qs.filter(branch_id__in=allowed)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(AuditEventSerializer(page, many=True).data)


class PrivilegedMFAEnrollAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        device = PrivilegedMFADevice.objects.filter(user=request.user).first()
        return Response(
            {
                "requires_mfa": user_requires_privileged_mfa(request.user),
                "enrolled": bool(device and device.is_verified),
                "session_verified": bool(request.session.get("ragnar_mfa_verified", False)),
            }
        )

    def post(self, request):
        secret = generate_totp_secret()
        device, _ = PrivilegedMFADevice.objects.update_or_create(
            user=request.user,
            defaults={"totp_secret": secret, "is_verified": False, "is_active": True},
        )
        return Response(
            {
                "otpauth_uri": build_otpauth_uri(request.user.username, device.totp_secret),
                "message": "Scan URI in authenticator app and confirm with /api/v1/mfa/verify/.",
            },
            status=status.HTTP_201_CREATED,
        )


class PrivilegedMFAVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = str(request.data.get("code", "")).strip()
        device = PrivilegedMFADevice.objects.filter(user=request.user, is_active=True).first()
        if not device:
            return Response({"error": "No MFA device enrolled."}, status=status.HTTP_400_BAD_REQUEST)
        if not device.is_verified:
            if verify_totp(device.totp_secret, code):
                device.is_verified = True
                device.verified_at = timezone.now()
                device.last_used_at = timezone.now()
                device.save()
                request.session["ragnar_mfa_verified"] = True
                log_audit_event(
                    actor=request.user,
                    event_category=AuditEvent.CAT_AUTH,
                    action="mfa_enrolled_and_verified",
                )
                return Response({"verified": True})
            return Response({"error": "Invalid TOTP code."}, status=status.HTTP_400_BAD_REQUEST)

        if verify_user_mfa_code(request.user, code):
            request.session["ragnar_mfa_verified"] = True
            return Response({"verified": True})
        return Response({"error": "Invalid TOTP code."}, status=status.HTTP_400_BAD_REQUEST)


class ProtectedDocumentDownloadAPIView(APIView):
    """Access-controlled confidential document download (no unauthenticated/cross-branch access)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        doc_rec = (
            PersonnelDocumentRecord.objects.select_related(
                "guard_profile", "guard_profile__employee", "guard_profile__branch", "document"
            )
            .filter(pk=pk)
            .first()
        )
        if not doc_rec:
            if request.user.is_superuser:
                return Response({"error": "Document record not found."}, status=status.HTTP_404_NOT_FOUND)
            return Response(
                {"error": "You do not have permission to download this document."},
                status=status.HTTP_403_FORBIDDEN,
            )

        is_owner = doc_rec.guard_profile.employee.employee_user_id_id == request.user.id
        if not is_owner:
            assert_branch_access(
                request.user,
                doc_rec.guard_profile.branch_id,
                role_scopes=["hr", "management"],
            )

        log_audit_event(
            actor=request.user,
            branch=doc_rec.guard_profile.branch,
            event_category=AuditEvent.CAT_PRIVACY,
            action="confidential_document_accessed",
            target_model="PersonnelDocumentRecord",
            target_id=doc_rec.id,
        )

        if not doc_rec.document.document:
            return Response({"error": "No uploaded file attached."}, status=status.HTTP_404_NOT_FOUND)

        resp = FileResponse(
            doc_rec.document.document.open("rb"),
            as_attachment=True,
            filename=os.path.basename(doc_rec.document.document.name),
        )
        resp["X-Content-Type-Options"] = "nosniff"
        return resp


class ShadowNexusContractAPIView(APIView):
    """Decoupled Shadow Nexus Ops integration contract (inactive in this phase)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not (request.user.is_superuser or get_allowed_branch_ids(request.user, ["management", "operations"])):
            raise PermissionDenied("Operations or management access required.")
        return Response(
            {
                "integration_name": "shadow_nexus_ops",
                "mode": "decoupled_contract_only",
                "live_integration_enabled": False,
                "hrms_autonomous": True,
                "supported_outbound_events": [
                    "guard.eligibility_changed",
                    "guard.assignment_approved",
                    "guard.separated",
                    "schedule.published",
                ],
                "supported_inbound_contracts": [
                    "biometric.punch_batch.v1",
                    "site.incident_reference.v1",
                ],
                "api_version": "v1",
            }
        )


class OperationalReportsAPIView(APIView):
    """Branch-scoped Workforce Deployment, Compliance, Attendance, and Payroll reports."""

    permission_classes = [IsAuthenticated]
    report_kind = "deployments"

    def get(self, request):
        import csv
        import io
        from django.http import HttpResponse
        from ragnar_compliance.models import SecurityLicense
        from ragnar_deployments.models import AttendanceReconciliation, GuardAssignment
        from ragnar_payroll_ph.models import PayrollLine

        kind = self.report_kind
        rows = []
        headers = []

        if kind == "deployments":
            allowed = get_allowed_branch_ids(request.user, ["operations", "management", "hr"])
            if allowed is not None and not allowed:
                raise PermissionDenied("Operations, HR, or Management scope required.")
            qs = GuardAssignment.objects.select_related(
                "guard_profile", "guard_profile__branch", "security_post", "security_post__client_site"
            ).all()
            if allowed is not None:
                qs = qs.filter(guard_profile__branch_id__in=allowed)
            headers = ["personnel_number", "branch", "site", "post", "assignment_type", "start_date", "end_date", "approval_status"]
            for a in qs[:500]:
                rows.append([
                    a.guard_profile.personnel_number,
                    a.guard_profile.branch.code,
                    a.security_post.client_site.site_code,
                    a.security_post.post_code,
                    a.assignment_type,
                    str(a.start_date),
                    str(a.end_date or ""),
                    a.approval_status,
                ])
        elif kind == "compliance":
            allowed = get_allowed_branch_ids(request.user, ["hr", "operations", "management"])
            if allowed is not None and not allowed:
                raise PermissionDenied("Compliance report requires HR, Operations, or Management scope.")
            qs = SecurityLicense.objects.select_related("guard_profile", "guard_profile__branch").all()
            if allowed is not None:
                qs = qs.filter(guard_profile__branch_id__in=allowed)
            headers = ["personnel_number", "branch", "license_number", "category", "issued_date", "expiry_date", "verification_status"]
            for lic in qs[:500]:
                rows.append([
                    lic.guard_profile.personnel_number,
                    lic.guard_profile.branch.code,
                    lic.license_number,
                    lic.license_category,
                    str(lic.issued_date),
                    str(lic.expiry_date),
                    lic.verification_status,
                ])
        elif kind == "attendance":
            allowed = get_allowed_branch_ids(request.user, ["operations", "hr", "finance", "management"])
            if allowed is not None and not allowed:
                raise PermissionDenied("Branch scope required for attendance reports.")
            qs = AttendanceReconciliation.objects.select_related("guard_profile", "guard_profile__branch").all()
            if allowed is not None:
                qs = qs.filter(guard_profile__branch_id__in=allowed)
            headers = ["personnel_number", "branch", "attendance_date", "regular_minutes", "night_diff_minutes", "overtime_minutes", "late_minutes", "status"]
            for r in qs[:500]:
                rows.append([
                    r.guard_profile.personnel_number,
                    r.guard_profile.branch.code,
                    str(r.attendance_date),
                    r.regular_minutes,
                    r.night_diff_minutes,
                    r.overtime_minutes,
                    r.late_minutes,
                    r.reconciled_status,
                ])
        elif kind == "payroll":
            allowed = get_allowed_branch_ids(request.user, ["finance", "management"])
            if allowed is not None and not allowed:
                raise PermissionDenied("Finance or Management scope required for payroll reports.")
            qs = PayrollLine.objects.select_related("payroll_period", "guard_profile", "guard_profile__branch").all()
            if allowed is not None:
                qs = qs.filter(guard_profile__branch_id__in=allowed)
            headers = ["period_code", "personnel_number", "branch", "days_worked", "gross_pay", "total_deductions", "net_pay", "is_locked"]
            for ln in qs[:500]:
                rows.append([
                    ln.payroll_period.period_code,
                    ln.guard_profile.personnel_number,
                    ln.guard_profile.branch.code,
                    str(ln.days_worked),
                    str(ln.gross_pay),
                    str(ln.total_deductions),
                    str(ln.net_pay),
                    ln.is_locked,
                ])
        else:
            return Response({"error": "Unsupported report kind."}, status=status.HTTP_400_BAD_REQUEST)

        if request.query_params.get("export") == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(headers)
            writer.writerows(rows)
            resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="ragnar_{kind}_report.csv"'
            return resp

        return Response(
            {"report": kind, "headers": headers, "count": len(rows), "rows": [dict(zip(headers, r)) for r in rows]}
        )
