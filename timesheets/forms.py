from datetime import timedelta
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator

from hr.forms import DateInput
from hr.models import Employee

from .models import Timesheet

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class TimesheetForm(forms.ModelForm):
    """Weekly timesheet with one hours field per day."""

    class Meta:
        model = Timesheet
        fields = ["employee", "week_start", "notes"]
        widgets = {
            "week_start": DateInput(),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {"week_start": "Week starting (Monday)"}

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for i, name in enumerate(DAY_NAMES):
            self.fields[f"day_{i}"] = forms.DecimalField(
                label=name,
                max_digits=4,
                decimal_places=2,
                required=False,
                initial=Decimal("0"),
                validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("24"))],
                widget=forms.NumberInput(attrs={"step": "0.25", "min": "0", "max": "24", "class": "day-hours"}),
            )
        if self.instance.pk:
            for i, (_, hours) in enumerate(self.instance.hours_by_day()):
                self.fields[f"day_{i}"].initial = hours
            # the week and employee are fixed once the sheet exists
            self.fields["employee"].disabled = True
            self.fields["week_start"].disabled = True

        if user is not None and not user.is_admin:
            self.fields["employee"].queryset = Employee.objects.filter(pk=getattr(user.employee_profile, "pk", None))
            self.fields["employee"].initial = getattr(user.employee_profile, "pk", None)
            self.fields["employee"].widget = forms.HiddenInput()
        else:
            self.fields["employee"].queryset = Employee.objects.active()

    def day_fields(self):
        return [self[f"day_{i}"] for i in range(7)]

    def clean_week_start(self):
        week_start = self.cleaned_data["week_start"]
        if week_start.weekday() != 0:
            raise ValidationError("The week must start on a Monday.")
        return week_start

    def clean(self):
        cleaned = super().clean()
        employee = cleaned.get("employee")
        week_start = cleaned.get("week_start")
        if employee and week_start and not self.instance.pk:
            if Timesheet.objects.filter(employee=employee, week_start=week_start).exists():
                raise ValidationError("A timesheet for this employee and week already exists.")
        total = sum((cleaned.get(f"day_{i}") or Decimal("0")) for i in range(7))
        if total > Decimal("168"):
            raise ValidationError("Total hours for a week cannot exceed 168.")
        return cleaned

    def save(self, commit=True):
        timesheet = super().save(commit=commit)
        if commit:
            self.save_entries(timesheet)
        return timesheet

    def save_entries(self, timesheet):
        for i in range(7):
            hours = self.cleaned_data.get(f"day_{i}") or Decimal("0")
            day = timesheet.week_start + timedelta(days=i)
            timesheet.entries.update_or_create(date=day, defaults={"hours": hours})


class TimesheetFilterForm(forms.Form):
    status = forms.ChoiceField(
        required=False, choices=[("", "All statuses")] + list(Timesheet.Status.choices)
    )


class RejectForm(forms.Form):
    reason = forms.CharField(
        label="Reason for rejection",
        widget=forms.Textarea(attrs={"rows": 3}),
        max_length=500,
    )
