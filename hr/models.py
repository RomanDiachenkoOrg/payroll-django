from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.urls import reverse


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("hr:department_list")

    @property
    def active_employee_count(self):
        return self.employees.filter(status=Employee.Status.ACTIVE).count()


class EmployeeQuerySet(models.QuerySet):
    def active(self):
        return self.filter(status=Employee.Status.ACTIVE)

    def salaried(self):
        return self.filter(pay_type=Employee.PayType.SALARIED)

    def hourly(self):
        return self.filter(pay_type=Employee.PayType.HOURLY)


class Employee(models.Model):
    class PayType(models.TextChoices):
        SALARIED = "SALARIED", "Salaried (monthly)"
        HOURLY = "HOURLY", "Hourly"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    employee_no = models.CharField("employee no.", max_length=10, unique=True, editable=False)
    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30, blank=True)
    department = models.ForeignKey(
        Department, null=True, blank=True, on_delete=models.SET_NULL, related_name="employees"
    )
    job_title = models.CharField(max_length=100)
    pay_type = models.CharField(max_length=10, choices=PayType.choices, default=PayType.SALARIED)
    annual_salary = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    hire_date = models.DateField()
    termination_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    pension_opt_in = models.BooleanField("pension scheme", default=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employee",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EmployeeQuerySet.as_manager()

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return self.full_name

    def save(self, *args, **kwargs):
        if not self.employee_no:
            last = Employee.objects.order_by("-id").values_list("id", flat=True).first() or 0
            self.employee_no = f"E{last + 1001:04d}"
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("hr:employee_detail", args=[self.pk])

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    @property
    def is_hourly(self):
        return self.pay_type == self.PayType.HOURLY

    @property
    def pay_rate_display(self):
        if self.is_hourly:
            return f"${self.hourly_rate:,.2f} / hour" if self.hourly_rate else "-"
        return f"${self.annual_salary:,.2f} / year" if self.annual_salary else "-"

    @property
    def monthly_other_deductions(self):
        total = self.deductions.filter(deduction_type__is_active=True).aggregate(s=Sum("amount"))["s"]
        return total or Decimal("0.00")


class SalaryHistory(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="salary_history")
    effective_date = models.DateField()
    annual_salary = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    reason = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_date", "-id"]
        verbose_name_plural = "salary history"

    def __str__(self):
        return f"{self.employee} @ {self.effective_date}"

    @property
    def amount_display(self):
        if self.hourly_rate is not None:
            return f"${self.hourly_rate:,.2f} / hour"
        if self.annual_salary is not None:
            return f"${self.annual_salary:,.2f} / year"
        return "-"


class DeductionType(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    default_amount = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class EmployeeDeduction(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="deductions")
    deduction_type = models.ForeignKey(DeductionType, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        unique_together = [("employee", "deduction_type")]

    def __str__(self):
        return f"{self.deduction_type}: {self.amount}"
