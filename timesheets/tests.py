from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from hr.models import Employee

from . import services
from .models import Timesheet


def next_free_monday(employee):
    monday = date.today() - timedelta(days=date.today().weekday()) + timedelta(days=21)
    while Timesheet.objects.filter(employee=employee, week_start=monday).exists():
        monday += timedelta(days=7)
    return monday


class TimesheetTests(TestCase):
    def setUp(self):
        self.employee_user = User.objects.get(email="employee@acme.test")
        self.manager = User.objects.get(email="manager@acme.test")
        self.me = self.employee_user.employee

    def _post_sheet(self, hours, submit=False):
        monday = next_free_monday(self.me)
        data = {"employee": self.me.pk, "week_start": monday.isoformat(), "notes": ""}
        for i, h in enumerate(hours):
            data[f"day_{i}"] = str(h)
        if submit:
            data["submit"] = "1"
        self.client.force_login(self.employee_user)
        return self.client.post(reverse("timesheets:create"), data), monday

    def test_create_and_submit(self):
        resp, monday = self._post_sheet([9, 9, 9, 9, 9, 0, 0], submit=True)
        ts = Timesheet.objects.get(employee=self.me, week_start=monday)
        self.assertRedirects(resp, ts.get_absolute_url())
        self.assertEqual(ts.status, Timesheet.Status.SUBMITTED)
        self.assertEqual(ts.total_hours, Decimal("45"))
        self.assertEqual(ts.overtime_hours, Decimal("5"))

    def test_hours_out_of_range_rejected(self):
        resp, monday = self._post_sheet([25, 8, 8, 8, 8, 0, 0])
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Timesheet.objects.filter(employee=self.me, week_start=monday).exists())

    def test_week_must_start_on_monday(self):
        self.client.force_login(self.employee_user)
        tuesday = next_free_monday(self.me) + timedelta(days=1)
        resp = self.client.post(reverse("timesheets:create"), {"employee": self.me.pk, "week_start": tuesday})
        self.assertFormError(resp.context["form"], "week_start", "The week must start on a Monday.")

    def test_manager_approves_department_timesheet(self):
        ts = Timesheet.objects.filter(status="SUBMITTED", employee__department__code="ENG").first()
        services.approve(ts, self.manager)
        ts.refresh_from_db()
        self.assertEqual(ts.status, Timesheet.Status.APPROVED)
        self.assertEqual(ts.reviewed_by, self.manager)

    def test_manager_cannot_approve_other_department(self):
        ts = Timesheet.objects.filter(status="SUBMITTED").exclude(employee__department__code="ENG").first()
        with self.assertRaises(PermissionDenied):
            services.approve(ts, self.manager)

    def test_employee_cannot_approve(self):
        ts = Timesheet.objects.filter(status="SUBMITTED").first()
        with self.assertRaises(PermissionDenied):
            services.approve(ts, self.employee_user)

    def test_reject_requires_reason(self):
        ts = Timesheet.objects.filter(status="SUBMITTED", employee__department__code="ENG").first()
        with self.assertRaises(ValidationError):
            services.reject(ts, self.manager, "  ")
        services.reject(ts, self.manager, "Missing Friday")
        ts.refresh_from_db()
        self.assertEqual(ts.status, Timesheet.Status.REJECTED)
        self.assertEqual(ts.rejection_reason, "Missing Friday")

    def test_list_status_filter(self):
        self.client.force_login(User.objects.get(email="admin@acme.test"))
        resp = self.client.get(reverse("timesheets:list"), {"status": "APPROVED"})
        self.assertTrue(all(t.status == "APPROVED" for t in resp.context["timesheets"]))

    def test_inactive_employee_cannot_submit(self):
        admin = User.objects.get(email="admin@acme.test")
        emp = Employee.objects.filter(status="INACTIVE").first()
        ts = Timesheet.objects.create(employee=emp, week_start=next_free_monday(emp))
        ts.entries.create(date=ts.week_start, hours=8)
        with self.assertRaises(ValidationError):
            services.submit(ts, admin)
