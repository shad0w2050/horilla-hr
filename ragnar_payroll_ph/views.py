from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from horilla_api.api_methods.base.pagination import HorillaPageNumberPagination
from ragnar_org.permissions import assert_branch_access, get_allowed_branch_ids

from .models import (
    PayrollAdjustment,
    PayrollLine,
    PayrollPeriod,
    PayrollProfile,
    StatutoryConfiguration,
)
from .serializers import (
    PayrollAdjustmentSerializer,
    PayrollLineSerializer,
    PayrollPeriodSerializer,
    PayrollProfileSerializer,
    StatutoryConfigurationSerializer,
)
from .services import (
    compute_payroll_period,
    finalize_payroll_period,
    generate_bank_export_csv,
    generate_payroll_register_csv,
    mark_payroll_period_paid,
)

FINANCE_SCOPES = ["finance", "management"]


class StatutoryConfigurationAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not (request.user.is_superuser or get_allowed_branch_ids(request.user, FINANCE_SCOPES)):
            raise PermissionDenied("Finance or management role required.")
        qs = StatutoryConfiguration.objects.all()
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(
            StatutoryConfigurationSerializer(page, many=True).data
        )

    def post(self, request):
        if not (
            request.user.is_superuser
            or request.user.has_perm("ragnar_payroll_ph.add_statutoryconfiguration")
        ):
            raise PermissionDenied("Insufficient permissions to manage statutory configurations.")
        serializer = StatutoryConfigurationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        return Response(StatutoryConfigurationSerializer(obj).data, status=status.HTTP_201_CREATED)


class PayrollProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = get_allowed_branch_ids(request.user, role_scopes=FINANCE_SCOPES)
        qs = PayrollProfile.objects.select_related("guard_profile", "guard_profile__branch").all()
        if allowed is None:
            pass
        elif allowed:
            qs = qs.filter(guard_profile__branch_id__in=allowed)
        else:
            qs = qs.filter(guard_profile__employee__employee_user_id=request.user)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(PayrollProfileSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_payroll_ph.add_payrollprofile")):
            raise PermissionDenied("Insufficient permissions to create payroll profile.")
        serializer = PayrollProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["guard_profile"].branch_id,
            role_scopes=FINANCE_SCOPES,
        )
        obj = serializer.save()
        return Response(PayrollProfileSerializer(obj).data, status=status.HTTP_201_CREATED)


class PayrollPeriodAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        allowed = get_allowed_branch_ids(request.user, role_scopes=FINANCE_SCOPES)
        if allowed is not None and not allowed:
            raise PermissionDenied("Finance or management scope required.")
        if pk is not None:
            period = PayrollPeriod.objects.filter(pk=pk).first()
            if not period:
                return Response(
                    {"error": "Not permitted."},
                    status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
                )
            if period.branch_id:
                assert_branch_access(request.user, period.branch_id, role_scopes=FINANCE_SCOPES)
            return Response(PayrollPeriodSerializer(period).data)

        qs = PayrollPeriod.objects.all()
        if allowed is not None:
            qs = qs.filter(branch_id__in=allowed)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(PayrollPeriodSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_payroll_ph.add_payrollperiod")):
            raise PermissionDenied("Insufficient permissions to create payroll period.")
        serializer = PayrollPeriodSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        branch = serializer.validated_data.get("branch")
        if branch:
            assert_branch_access(request.user, branch.id, role_scopes=FINANCE_SCOPES)
        elif not request.user.is_superuser:
            raise PermissionDenied("Non-superusers must scope payroll periods to an assigned branch.")
        obj = serializer.save()
        return Response(PayrollPeriodSerializer(obj).data, status=status.HTTP_201_CREATED)


class PayrollPeriodActionAPIView(APIView):
    permission_classes = [IsAuthenticated]
    action_type = None

    def post(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_payroll_ph.change_payrollperiod")):
            raise PermissionDenied("Insufficient permissions for payroll period action.")
        period = PayrollPeriod.objects.filter(pk=pk).first()
        if not period:
            return Response(
                {"error": "Not permitted."},
                status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
            )
        if period.branch_id:
            assert_branch_access(request.user, period.branch_id, role_scopes=FINANCE_SCOPES)
        try:
            if self.action_type == "compute":
                res = compute_payroll_period(period=period)
            elif self.action_type == "finalize":
                res = finalize_payroll_period(period=period, finalized_by=request.user)
            elif self.action_type == "mark_paid":
                res = mark_payroll_period_paid(
                    period=period,
                    paid_by=request.user,
                    bank_export_reference=request.data.get("bank_export_reference", ""),
                )
            else:
                return Response({"error": "Invalid action."}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PayrollPeriodSerializer(res).data)


class PayrollPeriodExportAPIView(APIView):
    permission_classes = [IsAuthenticated]
    export_kind = "register"

    def get(self, request, pk):
        period = PayrollPeriod.objects.filter(pk=pk).first()
        if not period:
            return Response(
                {"error": "Not permitted."},
                status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
            )
        if period.branch_id:
            assert_branch_access(request.user, period.branch_id, role_scopes=FINANCE_SCOPES)
        elif not request.user.is_superuser:
            raise PermissionDenied("Branch-scoped finance access required.")
        try:
            content = (
                generate_bank_export_csv(period)
                if self.export_kind == "bank"
                else generate_payroll_register_csv(period)
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        resp = HttpResponse(content, content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = (
            f'attachment; filename="{period.period_code}_{self.export_kind}.csv"'
        )
        return resp


class PayrollPayslipsAPIView(APIView):
    """ESS-safe payslip view: guards read their own payslips; Finance reads branch-scoped."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = get_allowed_branch_ids(request.user, role_scopes=FINANCE_SCOPES)
        qs = PayrollLine.objects.select_related("payroll_period", "guard_profile").all()
        if allowed is None:
            pass
        elif allowed:
            qs = qs.filter(guard_profile__branch_id__in=allowed)
        else:
            qs = qs.filter(
                guard_profile__employee__employee_user_id=request.user,
                payroll_period__status__in=PayrollPeriod.LOCKED_STATUSES,
            )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(PayrollLineSerializer(page, many=True).data)


class PayrollAdjustmentAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = get_allowed_branch_ids(request.user, role_scopes=FINANCE_SCOPES)
        if allowed is not None and not allowed:
            raise PermissionDenied("Finance scope required.")
        qs = PayrollAdjustment.objects.select_related("guard_profile", "target_period").all()
        if allowed is not None:
            qs = qs.filter(guard_profile__branch_id__in=allowed)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(PayrollAdjustmentSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_payroll_ph.add_payrolladjustment")):
            raise PermissionDenied("Insufficient permissions to create payroll adjustment.")
        serializer = PayrollAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["guard_profile"].branch_id,
            role_scopes=FINANCE_SCOPES,
        )
        obj = serializer.save()
        return Response(PayrollAdjustmentSerializer(obj).data, status=status.HTTP_201_CREATED)
