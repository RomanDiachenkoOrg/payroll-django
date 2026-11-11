from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from accounts.mixins import AdminRequiredMixin, ManagerOrAdminMixin
from audit.models import AuditLog

from .access import can_view_employee, employees_visible_to
from .forms import DepartmentForm, EmployeeEditForm, EmployeeFilterForm, EmployeeForm, SalaryRaiseForm
from .models import Department, Employee


class EmployeeListView(ManagerOrAdminMixin, ListView):
    template_name = "hr/employee_list.html"
    context_object_name = "employees"

    SORT_FIELDS = {
        "name": ["last_name", "first_name"],
        "-name": ["-last_name", "-first_name"],
        "hire_date": ["hire_date", "last_name"],
        "-hire_date": ["-hire_date", "last_name"],
        "department": ["department__name", "last_name"],
    }

    def get_paginate_by(self, queryset):
        return settings.EMPLOYEES_PER_PAGE

    def get_queryset(self):
        qs = employees_visible_to(self.request.user)
        self.filter_form = EmployeeFilterForm(self.request.GET or None)
        sort = "name"
        if self.filter_form.is_valid():
            data = self.filter_form.cleaned_data
            if data["q"]:
                q = data["q"].strip()
                qs = qs.filter(
                    Q(first_name__icontains=q)
                    | Q(last_name__icontains=q)
                    | Q(email__icontains=q)
                    | Q(employee_no__iexact=q)
                    | Q(job_title__icontains=q)
                )
            if data["department"]:
                qs = qs.filter(department=data["department"])
            if data["status"]:
                qs = qs.filter(status=data["status"])
            sort = data["sort"] or "name"
        self.current_sort = sort
        return qs.order_by(*self.SORT_FIELDS.get(sort, self.SORT_FIELDS["name"]))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_form"] = self.filter_form
        ctx["current_sort"] = self.current_sort
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class EmployeeDetailView(LoginRequiredMixin, DetailView):
    model = Employee
    template_name = "hr/employee_detail.html"
    context_object_name = "employee"

    def get_object(self, queryset=None):
        employee = super().get_object(queryset)
        if not can_view_employee(self.request.user, employee):
            raise PermissionDenied
        return employee

    def get_context_data(self, **kwargs):
        from payroll.models import PayRun, Payslip

        ctx = super().get_context_data(**kwargs)
        employee = self.object
        ctx["salary_history"] = employee.salary_history.select_related("created_by")
        payslips = Payslip.objects.filter(employee=employee).select_related("pay_run")
        if not self.request.user.is_admin:
            payslips = payslips.filter(
                pay_run__status__in=[PayRun.Status.APPROVED, PayRun.Status.PAID]
            )
        ctx["payslips"] = payslips.order_by("-pay_run__period_start")
        ctx["deductions"] = employee.deductions.select_related("deduction_type")
        ctx["can_edit"] = self.request.user.is_admin
        return ctx


class MyProfileView(LoginRequiredMixin, View):
    def get(self, request):
        profile = request.user.employee_profile
        if profile is None:
            raise Http404("No employee profile is linked to this account.")
        return redirect("hr:employee_detail", pk=profile.pk)


class EmployeeCreateView(AdminRequiredMixin, CreateView):
    model = Employee
    form_class = EmployeeForm
    template_name = "hr/employee_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        emp = self.object
        emp.salary_history.create(
            effective_date=emp.hire_date,
            annual_salary=emp.annual_salary,
            hourly_rate=emp.hourly_rate,
            reason="Starting pay",
            created_by=self.request.user,
        )
        AuditLog.record(self.request.user, AuditLog.Action.CREATE, emp, f"Created employee {emp.full_name}")
        messages.success(self.request, f"Employee {emp.full_name} was created.")
        return response


class EmployeeUpdateView(AdminRequiredMixin, UpdateView):
    model = Employee
    form_class = EmployeeEditForm
    template_name = "hr/employee_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        changed = ", ".join(form.changed_data) or "no changes"
        AuditLog.record(self.request.user, AuditLog.Action.UPDATE, self.object, f"Updated: {changed}")
        messages.success(self.request, "Employee details were saved.")
        return response


class EmployeeDeactivateView(AdminRequiredMixin, View):
    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        if not employee.is_active:
            messages.info(request, f"{employee.full_name} is already inactive.")
        else:
            employee.status = Employee.Status.INACTIVE
            employee.termination_date = timezone.localdate()
            employee.save(update_fields=["status", "termination_date", "updated_at"])
            if employee.user_id:
                employee.user.is_active = False
                employee.user.save(update_fields=["is_active"])
            AuditLog.record(request.user, AuditLog.Action.UPDATE, employee, "Deactivated employee")
            messages.success(request, f"{employee.full_name} was deactivated.")
        return redirect(employee)


class EmployeeReactivateView(AdminRequiredMixin, View):
    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        employee.status = Employee.Status.ACTIVE
        employee.termination_date = None
        employee.save(update_fields=["status", "termination_date", "updated_at"])
        AuditLog.record(request.user, AuditLog.Action.UPDATE, employee, "Reactivated employee")
        messages.success(request, f"{employee.full_name} was reactivated.")
        return redirect(employee)


class SalaryRaiseView(AdminRequiredMixin, CreateView):
    form_class = SalaryRaiseForm
    template_name = "hr/salary_raise_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.employee = get_object_or_404(Employee, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["employee"] = self.employee
        return kwargs

    def get_initial(self):
        current = self.employee.hourly_rate if self.employee.is_hourly else self.employee.annual_salary
        return {"effective_date": timezone.localdate(), "amount": current}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        entry = form.save()
        AuditLog.record(
            self.request.user, AuditLog.Action.CREATE, entry,
            f"Pay change for {self.employee.full_name}: {entry.amount_display} from {entry.effective_date}",
        )
        messages.success(self.request, "Pay change was recorded.")
        return redirect(self.employee)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["employee"] = self.employee
        return ctx


# --- Departments -------------------------------------------------------------


class DepartmentListView(ManagerOrAdminMixin, ListView):
    model = Department
    template_name = "hr/department_list.html"
    context_object_name = "departments"

    def get_queryset(self):
        return Department.objects.annotate(
            active_count=Count("employees", filter=Q(employees__status=Employee.Status.ACTIVE)),
            total_count=Count("employees"),
        )


class DepartmentCreateView(AdminRequiredMixin, CreateView):
    model = Department
    form_class = DepartmentForm
    template_name = "hr/department_form.html"
    success_url = reverse_lazy("hr:department_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        AuditLog.record(self.request.user, AuditLog.Action.CREATE, self.object, f"Created department {self.object}")
        messages.success(self.request, f"Department {self.object} was created.")
        return response


class DepartmentUpdateView(AdminRequiredMixin, UpdateView):
    model = Department
    form_class = DepartmentForm
    template_name = "hr/department_form.html"
    success_url = reverse_lazy("hr:department_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        AuditLog.record(self.request.user, AuditLog.Action.UPDATE, self.object, f"Updated department {self.object}")
        messages.success(self.request, "Department was saved.")
        return response


class DepartmentDeleteView(AdminRequiredMixin, View):
    def post(self, request, pk):
        department = get_object_or_404(Department, pk=pk)
        active = department.active_employee_count
        if active:
            messages.error(
                request,
                f"Cannot delete {department.name}: it has {active} active employee(s). "
                "Reassign or deactivate them first.",
            )
            return redirect(reverse("hr:department_list"))
        name = department.name
        AuditLog.record(request.user, AuditLog.Action.DELETE, department, f"Deleted department {name}")
        department.delete()
        messages.success(request, f"Department {name} was deleted.")
        return redirect(reverse("hr:department_list"))
