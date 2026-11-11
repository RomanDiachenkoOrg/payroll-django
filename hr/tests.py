from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .forms import EmployeeForm
from .models import Department, Employee


def form_data(**overrides):
    data = {
        "first_name": "Test",
        "last_name": "Person",
        "email": "test.person@acme.test",
        "phone": "",
        "department": Department.objects.get(code="FIN").pk,
        "job_title": "Analyst",
        "pay_type": Employee.PayType.SALARIED,
        "annual_salary": "50000",
        "hourly_rate": "",
        "hire_date": date.today().isoformat(),
        "pension_opt_in": "on",
    }
    data.update(overrides)
    return data


class EmployeeFormTests(TestCase):
    def test_valid_form(self):
        form = EmployeeForm(data=form_data())
        self.assertTrue(form.is_valid(), form.errors)

    def test_required_fields(self):
        form = EmployeeForm(data=form_data(first_name="", email=""))
        self.assertFalse(form.is_valid())
        self.assertIn("first_name", form.errors)
        self.assertIn("email", form.errors)

    def test_email_format_and_uniqueness(self):
        self.assertIn("email", EmployeeForm(data=form_data(email="not-an-email")).errors)
        self.assertIn("email", EmployeeForm(data=form_data(email="ADMIN@acme.test")).errors)

    def test_salary_must_be_positive(self):
        form = EmployeeForm(data=form_data(annual_salary="0"))
        self.assertIn("annual_salary", form.errors)

    def test_hourly_requires_rate(self):
        form = EmployeeForm(data=form_data(pay_type=Employee.PayType.HOURLY, annual_salary=""))
        self.assertIn("hourly_rate", form.errors)

    def test_future_hire_date_rejected(self):
        future = (date.today() + timedelta(days=10)).isoformat()
        form = EmployeeForm(data=form_data(hire_date=future))
        self.assertIn("hire_date", form.errors)


class EmployeeViewTests(TestCase):
    def setUp(self):
        self.admin = User.objects.get(email="admin@acme.test")

    def test_list_search_and_filter(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("hr:employee_list"), {"q": "Garcia"})
        self.assertContains(resp, "Garcia")
        self.assertNotContains(resp, "Kim, Daniel")
        resp = self.client.get(reverse("hr:employee_list"), {"status": "INACTIVE"})
        self.assertEqual(
            resp.context["paginator"].count if resp.context["is_paginated"] else len(resp.context["employees"]),
            Employee.objects.filter(status="INACTIVE").count(),
        )

    def test_create_employee(self):
        self.client.force_login(self.admin)
        resp = self.client.post(reverse("hr:employee_create"), form_data())
        emp = Employee.objects.get(email="test.person@acme.test")
        self.assertRedirects(resp, emp.get_absolute_url())
        self.assertEqual(emp.salary_history.count(), 1)

    def test_deactivate(self):
        self.client.force_login(self.admin)
        emp = Employee.objects.get(last_name="Garcia")
        self.client.post(reverse("hr:employee_deactivate", args=[emp.pk]))
        emp.refresh_from_db()
        self.assertEqual(emp.status, Employee.Status.INACTIVE)

    def test_manager_sees_only_own_department(self):
        self.client.force_login(User.objects.get(email="manager@acme.test"))
        resp = self.client.get(reverse("hr:employee_list"), {"status": "ACTIVE"})
        depts = {e.department.code for e in resp.context["employees"]}
        self.assertEqual(depts, {"ENG"})

    def test_employee_cannot_view_others(self):
        self.client.force_login(User.objects.get(email="employee@acme.test"))
        other = Employee.objects.get(last_name="Garcia")
        self.assertEqual(self.client.get(other.get_absolute_url()).status_code, 403)
        self.assertEqual(self.client.get(reverse("hr:my_profile")).status_code, 302)


class DepartmentTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.get(email="admin@acme.test"))

    def test_cannot_delete_department_with_active_employees(self):
        dept = Department.objects.get(code="ENG")
        resp = self.client.post(reverse("hr:department_delete", args=[dept.pk]), follow=True)
        self.assertTrue(Department.objects.filter(pk=dept.pk).exists())
        self.assertContains(resp, "Cannot delete")

    def test_delete_empty_department(self):
        dept = Department.objects.create(name="Legal", code="LEG")
        self.client.post(reverse("hr:department_delete", args=[dept.pk]))
        self.assertFalse(Department.objects.filter(pk=dept.pk).exists())
