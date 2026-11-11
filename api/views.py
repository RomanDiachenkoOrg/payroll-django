from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from audit.models import AuditLog
from hr.access import employees_visible_to
from hr.models import Department, Employee
from payroll import services as payroll_services
from payroll.models import PayRun, Payslip
from timesheets import services as ts_services

from .permissions import IsAdminOrReadOnly, IsAdminRole
from .serializers import (
    DepartmentSerializer,
    EmployeeDetailSerializer,
    EmployeeSerializer,
    PayRunSerializer,
    PayslipSerializer,
    TimesheetSerializer,
)


@api_view(["GET"])
def me(request):
    user = request.user
    profile = user.employee_profile
    return Response(
        {
            "email": user.email,
            "name": user.get_full_name(),
            "role": user.role,
            "employee_id": profile.pk if profile else None,
        }
    )


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [IsAdminOrReadOnly]

    def destroy(self, request, *args, **kwargs):
        dept = self.get_object()
        if dept.active_employee_count:
            return Response(
                {"detail": "Cannot delete a department with active employees."},
                status=status.HTTP_409_CONFLICT,
            )
        AuditLog.record(request.user, AuditLog.Action.DELETE, dept, f"Deleted department {dept.name} (API)")
        return super().destroy(request, *args, **kwargs)


class EmployeeViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [IsAdminOrReadOnly]

    def get_serializer_class(self):
        return EmployeeDetailSerializer if self.action == "retrieve" else EmployeeSerializer

    def get_queryset(self):
        qs = employees_visible_to(self.request.user)
        params = self.request.query_params
        if params.get("department"):
            qs = qs.filter(department_id=params["department"])
        if params.get("status"):
            qs = qs.filter(status=params["status"].upper())
        if params.get("search"):
            term = params["search"]
            qs = qs.filter(Q(first_name__icontains=term) | Q(last_name__icontains=term) | Q(email__icontains=term))
        return qs.order_by("last_name", "first_name")

    def perform_create(self, serializer):
        emp = serializer.save()
        emp.salary_history.create(
            effective_date=emp.hire_date, annual_salary=emp.annual_salary,
            hourly_rate=emp.hourly_rate, reason="Starting pay", created_by=self.request.user,
        )
        AuditLog.record(self.request.user, AuditLog.Action.CREATE, emp, f"Created employee {emp.full_name} (API)")

    def perform_update(self, serializer):
        emp = serializer.save()
        AuditLog.record(self.request.user, AuditLog.Action.UPDATE, emp, "Updated employee (API)")

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        emp = self.get_object()
        emp.status = Employee.Status.INACTIVE
        emp.save(update_fields=["status", "updated_at"])
        AuditLog.record(request.user, AuditLog.Action.UPDATE, emp, "Deactivated employee (API)")
        return Response(EmployeeSerializer(emp).data)


class TimesheetViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TimesheetSerializer

    def get_queryset(self):
        qs = ts_services.timesheets_visible_to(self.request.user).prefetch_related("entries")
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())
        return qs

    def _transition(self, func, *args):
        ts = self.get_object()
        try:
            func(ts, self.request.user, *args)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(TimesheetSerializer(ts).data)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        return self._transition(ts_services.submit)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._transition(ts_services.approve)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._transition(ts_services.reject, request.data.get("reason", ""))


class PayRunViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = PayRun.objects.all()
    serializer_class = PayRunSerializer
    permission_classes = [IsAdminRole]

    def perform_create(self, serializer):
        run = serializer.save(created_by=self.request.user)
        AuditLog.record(self.request.user, AuditLog.Action.CREATE, run, f"Created {run} (API)")

    def _transition(self, func):
        run = self.get_object()
        try:
            func(run, self.request.user)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        run.refresh_from_db()
        return Response(PayRunSerializer(run).data)

    @action(detail=True, methods=["post"])
    def calculate(self, request, pk=None):
        return self._transition(payroll_services.calculate)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._transition(payroll_services.approve)

    @action(detail=True, methods=["post"], url_path="mark-paid")
    def mark_paid(self, request, pk=None):
        return self._transition(payroll_services.mark_paid)

    @action(detail=True, methods=["get"])
    def payslips(self, request, pk=None):
        run = self.get_object()
        qs = run.payslips.select_related("employee", "pay_run")
        return Response(PayslipSerializer(qs, many=True).data)


class PayslipViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PayslipSerializer

    def get_queryset(self):
        qs = Payslip.objects.select_related("employee", "pay_run")
        user = self.request.user
        if user.is_admin:
            return qs
        profile = user.employee_profile
        if profile is None:
            return qs.none()
        return qs.filter(
            employee=profile,
            pay_run__status__in=[PayRun.Status.APPROVED, PayRun.Status.PAID],
        )
