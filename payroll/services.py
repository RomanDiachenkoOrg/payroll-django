"""Pay run workflow: Draft -> Calculated -> Approved -> Paid."""
import logging
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from audit.models import AuditLog
from hr.models import Employee
from timesheets.models import Timesheet

from . import calculator
from .models import PayrollSettings, PayRun, Payslip, TaxBracket

logger = logging.getLogger("payroll")


def approved_weekly_hours(employee, period_start, period_end):
    """Total hours per approved week whose Monday falls inside the period."""
    sheets = Timesheet.objects.filter(
        employee=employee,
        status=Timesheet.Status.APPROVED,
        week_start__gte=period_start,
        week_start__lte=period_end,
    ).prefetch_related("entries")
    return [ts.total_hours for ts in sheets]


def eligible_employees(pay_run):
    return (
        Employee.objects.active()
        .filter(hire_date__lte=pay_run.period_end)
        .select_related("department")
    )


@transaction.atomic
def calculate(pay_run, user=None):
    if not pay_run.can_calculate:
        raise ValidationError(f"A {pay_run.get_status_display().lower()} pay run cannot be recalculated.")

    cfg = PayrollSettings.load()
    brackets = TaxBracket.current() or list(calculator.DEFAULT_BRACKETS)
    pay_run.payslips.all().delete()

    created = 0
    for emp in eligible_employees(pay_run):
        regular = overtime = calculator.ZERO
        if emp.is_hourly:
            weeks = approved_weekly_hours(emp, pay_run.period_start, pay_run.period_end)
            regular, overtime = calculator.hourly_hours(weeks)
            gross = calculator.hourly_gross(emp.hourly_rate or 0, weeks)
        else:
            gross = calculator.salaried_gross(emp.annual_salary or 0)
        if gross <= 0:
            continue
        figures = calculator.calculate_payslip(
            gross,
            pension_opt_in=emp.pension_opt_in,
            other_deductions=emp.monthly_other_deductions,
            brackets=brackets,
            social_rate=cfg.social_rate,
            pension_rate=cfg.pension_rate,
        )
        Payslip.objects.create(
            pay_run=pay_run,
            employee=emp,
            department_name=emp.department.name if emp.department else "",
            pay_type=emp.pay_type,
            annual_salary=emp.annual_salary,
            hourly_rate=emp.hourly_rate,
            regular_hours=regular,
            overtime_hours=overtime,
            gross=figures.gross,
            income_tax=figures.income_tax,
            social=figures.social,
            pension=figures.pension,
            other_deductions=figures.other_deductions,
            net=figures.net,
        )
        created += 1

    pay_run.status = PayRun.Status.CALCULATED
    pay_run.calculated_at = timezone.now()
    pay_run.save()
    logger.info("Calculated %s: %s payslips", pay_run, created)
    AuditLog.record(user, AuditLog.Action.CALCULATE, pay_run, f"Calculated {pay_run}: {created} payslips")
    return created


def approve(pay_run, user):
    if not pay_run.can_approve:
        raise ValidationError("Only a calculated pay run with payslips can be approved.")
    pay_run.status = PayRun.Status.APPROVED
    pay_run.approved_by = user
    pay_run.approved_at = timezone.now()
    pay_run.save()
    AuditLog.record(user, AuditLog.Action.APPROVE, pay_run, f"Approved {pay_run}")


def mark_paid(pay_run, user):
    if not pay_run.can_mark_paid:
        raise ValidationError("Only an approved pay run can be marked as paid.")
    pay_run.status = PayRun.Status.PAID
    pay_run.paid_at = timezone.now()
    pay_run.save()
    AuditLog.record(user, AuditLog.Action.PAY, pay_run, f"Marked {pay_run} as paid")


def next_pay_date(today=None):
    today = today or timezone.localdate()
    upcoming = (
        PayRun.objects.exclude(status=PayRun.Status.PAID)
        .filter(pay_date__gte=today)
        .order_by("pay_date")
        .first()
    )
    if upcoming:
        return upcoming.pay_date
    day = PayrollSettings.load().pay_day
    candidate = today.replace(day=day)
    if candidate < today:
        year, month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        candidate = date(year, month, day)
    return candidate


def department_cost_report(date_from, date_to):
    """Payroll cost by department for approved/paid runs starting inside the range."""
    rows = (
        Payslip.objects.filter(
            pay_run__status__in=[PayRun.Status.APPROVED, PayRun.Status.PAID],
            pay_run__period_start__gte=date_from,
            pay_run__period_start__lte=date_to,
        )
        .values("department_name")
        .annotate(
            employees=Count("employee", distinct=True),
            gross=Sum("gross"),
            income_tax=Sum("income_tax"),
            social=Sum("social"),
            pension=Sum("pension"),
            other=Sum("other_deductions"),
            net=Sum("net"),
        )
        .order_by("department_name")
    )
    money_keys = ("gross", "income_tax", "social", "pension", "other", "net")
    return [{k: calculator.money(v or 0) if k in money_keys else v for k, v in r.items()} for r in rows]
