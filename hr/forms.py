from datetime import date
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError

from .models import Department, Employee, SalaryHistory


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m-%d")


class EmployeeForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = [
            "first_name",
            "last_name",
            "email",
            "phone",
            "department",
            "job_title",
            "pay_type",
            "annual_salary",
            "hourly_rate",
            "hire_date",
            "pension_opt_in",
        ]
        widgets = {"hire_date": DateInput()}
        help_texts = {
            "annual_salary": "Required for salaried employees.",
            "hourly_rate": "Required for hourly employees.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].required = True
        self.fields["department"].queryset = Department.objects.order_by("name")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = Employee.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("An employee with this email already exists.")
        return email

    def clean_hire_date(self):
        hire_date = self.cleaned_data["hire_date"]
        if self.instance.pk is None and hire_date > date.today():
            raise ValidationError("Hire date cannot be in the future.")
        return hire_date

    def clean(self):
        cleaned = super().clean()
        pay_type = cleaned.get("pay_type")
        if "annual_salary" not in self.fields:
            return cleaned
        salary = cleaned.get("annual_salary")
        rate = cleaned.get("hourly_rate")
        if pay_type == Employee.PayType.SALARIED:
            if salary is None:
                self.add_error("annual_salary", "Annual salary is required for salaried employees.")
            elif salary <= 0:
                self.add_error("annual_salary", "Salary must be greater than 0.")
            cleaned["hourly_rate"] = None
        elif pay_type == Employee.PayType.HOURLY:
            if rate is None:
                self.add_error("hourly_rate", "Hourly rate is required for hourly employees.")
            elif rate <= 0:
                self.add_error("hourly_rate", "Hourly rate must be greater than 0.")
            cleaned["annual_salary"] = None
        return cleaned


class EmployeeEditForm(EmployeeForm):
    """Edit form. Pay changes go through the salary history (raise) form."""

    class Meta(EmployeeForm.Meta):
        fields = [
            "first_name",
            "last_name",
            "email",
            "phone",
            "department",
            "job_title",
            "hire_date",
            "pension_opt_in",
        ]


class EmployeeFilterForm(forms.Form):
    SORT_CHOICES = [
        ("name", "Name (A-Z)"),
        ("-name", "Name (Z-A)"),
        ("hire_date", "Hire date (oldest)"),
        ("-hire_date", "Hire date (newest)"),
        ("department", "Department"),
    ]

    q = forms.CharField(required=False, label="Search")
    department = forms.ModelChoiceField(
        required=False, queryset=Department.objects.all(), empty_label="All departments"
    )
    status = forms.ChoiceField(
        required=False, choices=[("", "Any status")] + list(Employee.Status.choices)
    )
    sort = forms.ChoiceField(required=False, choices=SORT_CHOICES)


class SalaryRaiseForm(forms.ModelForm):
    amount = forms.DecimalField(max_digits=12, decimal_places=2, label="New amount")

    class Meta:
        model = SalaryHistory
        fields = ["effective_date", "amount", "reason"]
        widgets = {"effective_date": DateInput()}

    def __init__(self, *args, employee=None, **kwargs):
        self.employee = employee
        super().__init__(*args, **kwargs)
        if employee is not None:
            self.fields["amount"].label = (
                "New hourly rate (USD)" if employee.is_hourly else "New annual salary (USD)"
            )
        self.fields["reason"].required = True

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= Decimal("0"):
            raise ValidationError("Amount must be greater than 0.")
        return amount

    def save(self, commit=True):
        entry = super().save(commit=False)
        entry.employee = self.employee
        amount = self.cleaned_data["amount"]
        if self.employee.is_hourly:
            entry.hourly_rate = amount
        else:
            entry.annual_salary = amount
        if commit:
            entry.save()
            if entry.effective_date <= date.today():
                if self.employee.is_hourly:
                    self.employee.hourly_rate = amount
                else:
                    self.employee.annual_salary = amount
                self.employee.save(update_fields=["hourly_rate", "annual_salary", "updated_at"])
        return entry


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ["name", "code", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()
