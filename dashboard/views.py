from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.views.generic import TemplateView

from accounts.roles import ADMIN, MANAGER
from hr.models import Department, Employee
from payroll.models import PayRun, Payslip
from payroll.services import next_pay_date
from timesheets.models import Timesheet
from timesheets.services import timesheets_visible_to


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        role = user.role
        ctx["role"] = role

        pending = timesheets_visible_to(user).filter(status=Timesheet.Status.SUBMITTED)
        if role == MANAGER and user.employee_profile:
            pending = pending.exclude(employee=user.employee_profile)
        ctx["pending_timesheets"] = pending.count()
        ctx["next_pay_date"] = next_pay_date()

        if role in (ADMIN, MANAGER):
            employees = Employee.objects.active()
            if role == MANAGER:
                employees = employees.filter(department=user.managed_department)
            ctx["headcount"] = employees.count()
            last_paid = PayRun.objects.filter(status=PayRun.Status.PAID).order_by("-period_start").first()
            ctx["last_paid_run"] = last_paid
            ctx["last_paid_totals"] = last_paid.totals() if last_paid else None

            recent = list(PayRun.objects.order_by("-period_start")[:6])[::-1]
            ctx["chart_labels"] = [f"{r.period_start:%b %Y}" for r in recent]
            ctx["chart_values"] = [float(r.totals()["gross"]) for r in recent]

            ctx["departments"] = Department.objects.annotate(
                active=Count("employees", filter=Q(employees__status=Employee.Status.ACTIVE))
            ).order_by("name")
            ctx["recent_timesheets"] = pending.select_related("employee")[:5]
        else:
            profile = user.employee_profile
            ctx["profile"] = profile
            if profile:
                ctx["latest_payslip"] = (
                    Payslip.objects.filter(
                        employee=profile,
                        pay_run__status__in=[PayRun.Status.APPROVED, PayRun.Status.PAID],
                    )
                    .select_related("pay_run")
                    .order_by("-pay_run__period_start")
                    .first()
                )
                ctx["my_timesheets"] = Timesheet.objects.filter(employee=profile).order_by("-week_start")[:5]
        return ctx
