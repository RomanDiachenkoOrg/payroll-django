from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse

from hr.models import Employee
from payroll.calculator import split_weekly_hours


class Timesheet(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="timesheets")
    week_start = models.DateField(help_text="Monday of the week")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="reviewed_timesheets",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-week_start", "employee__last_name"]
        unique_together = [("employee", "week_start")]
        permissions = [("approve_timesheet", "Can approve or reject timesheets")]

    def __str__(self):
        return f"{self.employee} - week of {self.week_start:%Y-%m-%d}"

    def get_absolute_url(self):
        return reverse("timesheets:detail", args=[self.pk])

    @property
    def week_end(self):
        return self.week_start + timedelta(days=6)

    @property
    def is_editable(self):
        return self.status in (self.Status.DRAFT, self.Status.REJECTED)

    @property
    def total_hours(self):
        return sum((e.hours for e in self.entries.all()), Decimal("0"))

    @property
    def regular_hours(self):
        return split_weekly_hours(self.total_hours)[0]

    @property
    def overtime_hours(self):
        return split_weekly_hours(self.total_hours)[1]

    def hours_by_day(self):
        by_date = {e.date: e.hours for e in self.entries.all()}
        return [
            (self.week_start + timedelta(days=i), by_date.get(self.week_start + timedelta(days=i), Decimal("0")))
            for i in range(7)
        ]


class TimesheetEntry(models.Model):
    timesheet = models.ForeignKey(Timesheet, on_delete=models.CASCADE, related_name="entries")
    date = models.DateField()
    hours = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ["date"]
        unique_together = [("timesheet", "date")]
        verbose_name_plural = "timesheet entries"

    def __str__(self):
        return f"{self.date}: {self.hours}h"
