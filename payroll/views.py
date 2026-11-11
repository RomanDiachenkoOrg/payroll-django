import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from accounts.mixins import AdminRequiredMixin
from audit.models import AuditLog

from . import services
from .forms import PayrollSettingsForm, PayRunForm, ReportForm, TaxBracketFormSet
from .models import PayrollSettings, PayRun, Payslip, TaxBracket


class PayRunListView(AdminRequiredMixin, ListView):
    model = PayRun
    template_name = "payroll/payrun_list.html"
    context_object_name = "pay_runs"
    paginate_by = 12

    def get_queryset(self):
        qs = PayRun.objects.all()
        status = self.request.GET.get("status")
        if status in PayRun.Status.values:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = PayRun.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        return ctx


class PayRunCreateView(AdminRequiredMixin, CreateView):
    model = PayRun
    form_class = PayRunForm
    template_name = "payroll/payrun_form.html"

    def get_initial(self):
        today = timezone.localdate()
        start = today.replace(day=1)
        nxt = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        end = nxt - timedelta(days=1)
        day = PayrollSettings.load().pay_day
        return {"period_start": start, "period_end": end, "pay_date": today.replace(day=day)}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        AuditLog.record(self.request.user, AuditLog.Action.CREATE, self.object, f"Created {self.object}")
        messages.success(self.request, f"{self.object} was created as a draft.")
        return response


class PayRunDetailView(AdminRequiredMixin, DetailView):
    model = PayRun
    template_name = "payroll/payrun_detail.html"
    context_object_name = "pay_run"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["payslips"] = self.object.payslips.select_related("employee")
        ctx["totals"] = self.object.totals()
        return ctx


class PayRunActionView(AdminRequiredMixin, View):
    """POST-only endpoint for calculate / approve / pay transitions."""

    action = None

    def post(self, request, pk):
        with transaction.atomic():
            pay_run = get_object_or_404(PayRun.objects.select_for_update(), pk=pk)
            try:
                if self.action == "calculate":
                    count = services.calculate(pay_run, request.user)
                    messages.success(request, f"Calculated {count} payslips.")
                elif self.action == "approve":
                    services.approve(pay_run, request.user)
                    messages.success(request, f"{pay_run} was approved.")
                elif self.action == "pay":
                    services.mark_paid(pay_run, request.user)
                    messages.success(request, f"{pay_run} was marked as paid and is now locked.")
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
        return redirect(pay_run)


def _payslip_for(user, pk):
    payslip = get_object_or_404(Payslip.objects.select_related("pay_run", "employee", "employee__department"), pk=pk)
    if user.is_admin:
        return payslip
    own = user.employee_profile
    released = payslip.pay_run.status in (PayRun.Status.APPROVED, PayRun.Status.PAID)
    if own is not None and payslip.employee_id == own.pk and released:
        return payslip
    raise PermissionDenied


class PayslipDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        payslip = _payslip_for(request.user, pk)
        template = "payroll/payslip_print.html" if request.GET.get("print") else "payroll/payslip_detail.html"
        return render(
            request,
            template,
            {"payslip": payslip, "settings": PayrollSettings.load()},
        )


class PayslipCSVView(LoginRequiredMixin, View):
    def get(self, request, pk):
        p = _payslip_for(request.user, pk)
        filename = f"payslip_{p.employee.employee_no}_{p.pay_run.period_start:%Y_%m}.csv"
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        writer = csv.writer(response)
        writer.writerow(["Field", "Value"])
        writer.writerow(["Employee", p.employee.full_name])
        writer.writerow(["Employee no.", p.employee.employee_no])
        writer.writerow(["Department", p.department_name])
        writer.writerow(["Period", f"{p.pay_run.period_start:%Y-%m-%d} - {p.pay_run.period_end:%Y-%m-%d}"])
        writer.writerow(["Pay date", f"{p.pay_run.pay_date:%Y-%m-%d}"])
        writer.writerow(["Pay type", p.get_pay_type_display()])
        if p.pay_type == "HOURLY":
            writer.writerow(["Regular hours", p.regular_hours])
            writer.writerow(["Overtime hours", p.overtime_hours])
            writer.writerow(["Hourly rate", p.hourly_rate])
        writer.writerow(["Gross pay", p.gross])
        writer.writerow(["Income tax", p.income_tax])
        writer.writerow(["Social contribution", p.social])
        writer.writerow(["Pension", p.pension])
        writer.writerow(["Net pay", p.net])
        writer.writerow(["Currency", PayrollSettings.load().currency])
        AuditLog.record(request.user, AuditLog.Action.EXPORT, p, "Exported payslip CSV")
        return response


class ReportView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "payroll.view_reports"
    template_name = "payroll/report.html"

    def get_form(self):
        data = self.request.GET if "date_from" in self.request.GET else None
        return ReportForm(data, initial=ReportForm.default_range(timezone.localdate()))

    def get_rows(self, form):
        if form.is_bound and form.is_valid():
            rng = form.cleaned_data["date_from"], form.cleaned_data["date_to"]
        else:
            initial = ReportForm.default_range(timezone.localdate())
            rng = initial["date_from"], initial["date_to"]
        return rng, services.department_cost_report(*rng)

    def get(self, request):
        form = self.get_form()
        (date_from, date_to), rows = self.get_rows(form)
        totals = {
            key: sum((r[key] or 0) for r in rows)
            for key in ("gross", "income_tax", "social", "pension", "other", "net")
        }
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "rows": rows,
                "totals": totals,
                "date_from": date_from,
                "date_to": date_to,
                "querystring": request.GET.urlencode(),
                "chart_labels": [r["department_name"] or "Unassigned" for r in rows],
                "chart_values": [float(r["gross"] or 0) for r in rows],
            },
        )


class ReportCSVView(ReportView):
    def get(self, request):
        form = self.get_form()
        (date_from, date_to), rows = self.get_rows(form)
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="payroll_by_department_{date_from:%Y%m%d}_{date_to:%Y%m%d}.csv"'
        )
        writer = csv.writer(response)
        writer.writerow(
            ["Department", "Employees", "Gross", "Income tax", "Social", "Pension", "Other deductions", "Net"]
        )
        for r in rows:
            writer.writerow(
                [
                    r["department_name"] or "Unassigned",
                    r["employees"],
                    r["gross"],
                    r["income_tax"],
                    r["social"],
                    r["pension"],
                    r["other"],
                    r["net"],
                ]
            )
        AuditLog.objects.create(
            user=request.user,
            action=AuditLog.Action.EXPORT,
            entity="Report",
            details=f"Department cost report {date_from} - {date_to}",
        )
        return response


class SettingsView(AdminRequiredMixin, View):
    template_name = "payroll/settings.html"

    def get(self, request):
        return render(
            request,
            self.template_name,
            {
                "settings_form": PayrollSettingsForm(instance=PayrollSettings.load(), prefix="cfg"),
                "formset": TaxBracketFormSet(queryset=TaxBracket.objects.all(), prefix="brackets"),
            },
        )

    def post(self, request):
        settings_form = PayrollSettingsForm(request.POST, instance=PayrollSettings.load(), prefix="cfg")
        formset = TaxBracketFormSet(request.POST, queryset=TaxBracket.objects.all(), prefix="brackets")
        if settings_form.is_valid() and formset.is_valid():
            with transaction.atomic():
                settings_form.save()
                formset.save()
            AuditLog.record(request.user, AuditLog.Action.UPDATE, settings_form.instance, "Updated tax brackets and rates")
            messages.success(request, "Settings were saved.")
            return redirect("payroll:settings")
        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"settings_form": settings_form, "formset": formset})
