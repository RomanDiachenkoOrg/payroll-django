from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.urls import reverse

from hr.models import Employee

from .calculator import Bracket, money


class TaxBracket(models.Model):
    lower = models.DecimalField("from (USD)", max_digits=12, decimal_places=2)
    upper = models.DecimalField(
        "to (USD)", max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Leave empty for the top bracket.",
    )
    rate = models.DecimalField(
        max_digits=5, decimal_places=4,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
        help_text="Fraction, e.g. 0.15 for 15%",
    )

    class Meta:
        ordering = ["lower"]

    def __str__(self):
        upper = f"{self.upper:,.2f}" if self.upper is not None else "and above"
        return f"{self.lower:,.2f} - {upper}: {self.rate * 100:.2f}%"

    def as_bracket(self):
        return Bracket(self.lower, self.upper, self.rate)

    @classmethod
    def current(cls):
        return [b.as_bracket() for b in cls.objects.all()]


class PayrollSettings(models.Model):
    company_name = models.CharField(max_length=100, default="Acme Corp.")
    social_rate = models.DecimalField(
        "social contribution rate", max_digits=5, decimal_places=4, default=Decimal("0.05")
    )
    pension_rate = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.03"))
    pay_day = models.PositiveSmallIntegerField(
        default=28, validators=[MinValueValidator(1), MaxValueValidator(28)],
        help_text="Day of the month salaries are paid.",
    )
    currency = models.CharField(max_length=3, default="USD")

    class Meta:
        verbose_name = "payroll settings"
        verbose_name_plural = "payroll settings"

    def __str__(self):
        return "Payroll settings"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class PayRun(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        CALCULATED = "CALCULATED", "Calculated"
        APPROVED = "APPROVED", "Approved"
        PAID = "PAID", "Paid"

    period_start = models.DateField()
    period_end = models.DateField()
    pay_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    notes = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    calculated_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-period_start"]
        permissions = [
            ("approve_payrun", "Can approve pay runs and mark them paid"),
            ("view_reports", "Can view payroll reports"),
        ]

    def __str__(self):
        return f"Pay run {self.period_start:%b %Y}"

    def get_absolute_url(self):
        return reverse("payroll:payrun_detail", args=[self.pk])

    @property
    def is_locked(self):
        return self.status == self.Status.PAID

    @property
    def can_calculate(self):
        return self.status in (self.Status.DRAFT, self.Status.CALCULATED)

    @property
    def can_approve(self):
        return self.status == self.Status.CALCULATED and self.payslips.exists()

    @property
    def can_mark_paid(self):
        return self.status == self.Status.APPROVED

    def totals(self):
        agg = self.payslips.aggregate(
            gross=Sum("gross"),
            income_tax=Sum("income_tax"),
            social=Sum("social"),
            pension=Sum("pension"),
            other=Sum("other_deductions"),
            net=Sum("net"),
        )
        return {k: money(v or 0) for k, v in agg.items()}


class Payslip(models.Model):
    pay_run = models.ForeignKey(PayRun, on_delete=models.CASCADE, related_name="payslips")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="payslips")
    department_name = models.CharField(max_length=100, blank=True)
    pay_type = models.CharField(max_length=10, choices=Employee.PayType.choices)
    annual_salary = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    regular_hours = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0"))
    overtime_hours = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0"))
    gross = models.DecimalField(max_digits=12, decimal_places=2)
    income_tax = models.DecimalField(max_digits=12, decimal_places=2)
    social = models.DecimalField("social contribution", max_digits=12, decimal_places=2)
    pension = models.DecimalField(max_digits=12, decimal_places=2)
    other_deductions = models.DecimalField(max_digits=12, decimal_places=2)
    net = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["employee__last_name", "employee__first_name"]
        unique_together = [("pay_run", "employee")]

    def __str__(self):
        return f"Payslip {self.employee} / {self.pay_run.period_start:%b %Y}"

    def get_absolute_url(self):
        return reverse("payroll:payslip_detail", args=[self.pk])

    @property
    def total_deductions(self):
        return self.income_tax + self.social + self.pension + self.other_deductions
