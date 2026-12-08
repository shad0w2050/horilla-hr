from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from horilla_api.api_methods.base.pagination import HorillaPageNumberPagination
from ragnar_guards.models import GuardProfile
from ragnar_org.models import SecurityPost
from ragnar_org.permissions import assert_branch_access, assert_site_access, get_allowed_branch_ids

from .models import (
    AttendanceReconciliation,
    DeploymentHistory,
    DutySchedule,
    GuardAssignment,
    ReliefAssignment,
)
from .serializers import (
    AttendanceReconciliationSerializer,
    DeploymentHistorySerializer,
    DutyScheduleSerializer,
    GuardAssignmentSerializer,
    ReliefAssignmentSerializer,
)
from .services import (
    approve_guard_assignment,
    assign_and_approve_reliever,
    create_duty_schedule,
    create_guard_assignment,
    reconcile_schedule_attendance,
)

OPS_SCOPES = ["operations", "management", "hr"]
OPS_WRITE_SCOPES = ["operations", "management"]


def _scope_branch_or_self(qs, user, role_scopes, branch_lookup="guard_profile__branch_id"):
    allowed = get_allowed_branch_ids(user, role_scopes=role_scopes)
    if allowed is None:
        return qs
    if allowed:
        return qs.filter(**{f"{branch_lookup}__in": allowed})
    return qs.filter(guard_profile__employee__employee_user_id=user)


class GuardAssignmentAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        if pk is not None:
            obj = GuardAssignment.objects.select_related(
                "guard_profile", "guard_profile__employee", "security_post__client_site"
            ).filter(pk=pk).first()
            if not obj:
                return Response(
                    {"error": "Not permitted."},
                    status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
                )
            if obj.guard_profile.employee.employee_user_id_id != request.user.id:
                assert_branch_access(request.user, obj.guard_profile.branch_id, role_scopes=OPS_SCOPES)
            return Response(GuardAssignmentSerializer(obj).data)

        qs = _scope_branch_or_self(
            GuardAssignment.objects.select_related("guard_profile", "security_post").all(),
            request.user,
            OPS_SCOPES,
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(GuardAssignmentSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_deployments.add_guardassignment")):
            raise PermissionDenied("Insufficient permissions to create assignments.")
        serializer = GuardAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        assert_site_access(request.user, d["security_post"].client_site, role_scopes=OPS_WRITE_SCOPES)
        assert_branch_access(request.user, d["guard_profile"].branch_id, role_scopes=OPS_WRITE_SCOPES)
        try:
            obj = create_guard_assignment(
                guard_profile=d["guard_profile"],
                security_post=d["security_post"],
                start_date=d["start_date"],
                end_date=d.get("end_date"),
                assignment_type=d.get("assignment_type", GuardAssignment.TYPE_REGULAR),
                assigned_by=request.user,
                reason=d.get("reason", ""),
                notes=d.get("notes", ""),
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(GuardAssignmentSerializer(obj).data, status=status.HTTP_201_CREATED)


class GuardAssignmentApproveAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_deployments.change_guardassignment")):
            raise PermissionDenied("Insufficient permissions to approve assignments.")
        obj = GuardAssignment.objects.select_related(
            "guard_profile", "guard_profile__employee", "security_post__client_site"
        ).filter(pk=pk).first()
        if not obj:
            return Response(
                {"error": "Not permitted."},
                status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
            )
        assert_site_access(request.user, obj.security_post.client_site, role_scopes=OPS_WRITE_SCOPES)
        try:
            updated = approve_guard_assignment(assignment=obj, approved_by=request.user)
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(GuardAssignmentSerializer(updated).data)


class DeploymentHistoryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = _scope_branch_or_self(
            DeploymentHistory.objects.select_related("guard_profile", "security_post", "client_site").all(),
            request.user,
            OPS_SCOPES,
            branch_lookup="branch_id",
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(DeploymentHistorySerializer(page, many=True).data)


class DutyScheduleAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = _scope_branch_or_self(
            DutySchedule.objects.select_related("guard_profile", "security_post").all(),
            request.user,
            OPS_SCOPES,
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(DutyScheduleSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_deployments.add_dutyschedule")):
            raise PermissionDenied("Insufficient permissions to create duty schedules.")
        serializer = DutyScheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        assert_site_access(request.user, d["security_post"].client_site, role_scopes=OPS_WRITE_SCOPES)
        try:
            sched = create_duty_schedule(
                guard_profile=d["guard_profile"],
                security_post=d["security_post"],
                duty_date=d["duty_date"],
                start_time=d["start_time"],
                end_time=d["end_time"],
                assignment=d.get("assignment"),
                is_rest_day=d.get("is_rest_day", False),
                holiday_type=d.get("holiday_type", DutySchedule.HOLIDAY_NONE),
                is_overtime_authorized=d.get("is_overtime_authorized", False),
                notes=d.get("notes", ""),
                created_by=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(DutyScheduleSerializer(sched).data, status=status.HTTP_201_CREATED)


class ReliefAssignmentAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = _scope_branch_or_self(
            ReliefAssignment.objects.select_related("reliever_guard", "original_guard", "security_post").all(),
            request.user,
            OPS_SCOPES,
            branch_lookup="reliever_guard__branch_id",
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(ReliefAssignmentSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_deployments.add_reliefassignment")):
            raise PermissionDenied("Insufficient permissions to assign relievers.")
        absent_sched = DutySchedule.objects.select_related(
            "guard_profile", "security_post__client_site"
        ).filter(pk=request.data.get("absent_schedule")).first()
        reliever = GuardProfile.objects.filter(pk=request.data.get("reliever_guard")).first()
        if not absent_sched or not reliever:
            return Response({"error": "Invalid absent_schedule or reliever_guard."}, status=status.HTTP_400_BAD_REQUEST)
        assert_site_access(request.user, absent_sched.security_post.client_site, role_scopes=OPS_WRITE_SCOPES)
        try:
            relief = assign_and_approve_reliever(
                absent_schedule=absent_sched,
                reliever_guard=reliever,
                relief_reason=request.data.get("relief_reason", ReliefAssignment.REASON_EMERGENCY),
                approved_by=request.user,
                notes=request.data.get("notes", ""),
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ReliefAssignmentSerializer(relief).data, status=status.HTTP_201_CREATED)


class AttendanceReconciliationAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = _scope_branch_or_self(
            AttendanceReconciliation.objects.select_related("guard_profile", "duty_schedule").all(),
            request.user,
            ["hr", "operations", "finance", "management"],
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(
            AttendanceReconciliationSerializer(page, many=True).data
        )

    def post(self, request):
        if not (
            request.user.is_superuser
            or request.user.has_perm("ragnar_deployments.add_attendancereconciliation")
        ):
            raise PermissionDenied("Insufficient permissions to reconcile attendance.")
        sched = DutySchedule.objects.select_related("guard_profile", "security_post__client_site").filter(
            pk=request.data.get("duty_schedule")
        ).first()
        if not sched:
            return Response({"error": "duty_schedule is required."}, status=status.HTTP_400_BAD_REQUEST)
        assert_branch_access(request.user, sched.guard_profile.branch_id, role_scopes=OPS_SCOPES)
        clock_in = parse_datetime(str(request.data.get("clock_in", "")))
        clock_out = parse_datetime(str(request.data.get("clock_out", "")))
        if not clock_in or not clock_out:
            return Response({"error": "Valid ISO clock_in and clock_out datetimes are required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            rec = reconcile_schedule_attendance(
                schedule=sched,
                clock_in=clock_in,
                clock_out=clock_out,
                source=request.data.get("source", AttendanceReconciliation.SOURCE_MANUAL),
                overtime_approved=bool(request.data.get("overtime_approved", False)),
                approved_by=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AttendanceReconciliationSerializer(rec).data, status=status.HTTP_201_CREATED)


class BiometricAttendanceImportAPIView(APIView):
    """Batch biometric punch import reconciled against DutySchedule and DOLE rules."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not (
            request.user.is_superuser
            or request.user.has_perm("ragnar_deployments.add_attendancereconciliation")
        ):
            raise PermissionDenied("Insufficient permissions to import biometric attendance.")

        rows = request.data.get("records")
        if not isinstance(rows, list) or not rows:
            return Response(
                {"error": "'records' must be a non-empty list of punch entries."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = []
        for idx, row in enumerate(rows):
            pn = row.get("personnel_number")
            sched_id = row.get("duty_schedule")
            clock_in = parse_datetime(str(row.get("clock_in", "")))
            clock_out = parse_datetime(str(row.get("clock_out", "")))
            if not clock_in or not clock_out:
                results.append({"index": idx, "status": "error", "detail": "Invalid clock_in/clock_out."})
                continue

            sched = None
            if sched_id:
                sched = DutySchedule.objects.select_related("guard_profile", "security_post__client_site").filter(pk=sched_id).first()
            elif pn and row.get("duty_date"):
                sched = DutySchedule.objects.select_related("guard_profile", "security_post__client_site").filter(
                    guard_profile__personnel_number=pn,
                    duty_date=row["duty_date"],
                ).first()

            if not sched:
                results.append({"index": idx, "status": "exception", "detail": "Matching DutySchedule not found."})
                continue

            assert_branch_access(request.user, sched.guard_profile.branch_id, role_scopes=OPS_SCOPES)
            try:
                rec = reconcile_schedule_attendance(
                    schedule=sched,
                    clock_in=clock_in,
                    clock_out=clock_out,
                    source=AttendanceReconciliation.SOURCE_BIOMETRIC,
                    overtime_approved=bool(row.get("overtime_approved", False)),
                    approved_by=request.user,
                )
                results.append(
                    {
                        "index": idx,
                        "status": "reconciled",
                        "reconciliation_id": rec.id,
                        "night_diff_minutes": rec.night_diff_minutes,
                        "overtime_minutes": rec.overtime_minutes,
                    }
                )
            except DjangoValidationError as exc:
                results.append({"index": idx, "status": "error", "detail": exc.messages})

        return Response({"processed": len(results), "results": results}, status=status.HTTP_200_OK)
