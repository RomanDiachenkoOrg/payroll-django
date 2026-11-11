from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import User
from hr.models import Department, Employee

from . import calculator, services
from .models import PayRun

D = Decimal


class CalculatorTests(SimpleTestCase):
    def test_salaried_gross_is_annual_over_twelve(self):
        self.assertEqual(calculator.salaried_gross(D("60000")), D("5000.00"))
        self.assertEqual(calculator.salaried_gross(D("50000")), D("4166.67"))

    def test_weekly_overtime_split(self):
        self.assertEqual(calculator.split_weekly_hours(D("40")), (D("40"), D("0")))
        self.assertEqual(calculator.split_weekly_hours(D("45.5")), (D("40"), D("5.5")))
        self.assertEqual(calculator.split_weekly_hours(D("12")), (D("12"), D("0")))

    def test_hourly_gross_with_overtime_per_week(self):
        # week 1: 44h -> 40 regular + 4 OT; week 2: 30h regular
        gross = calculator.hourly_gross(D("20"), [D("44"), D("30")])
        self.assertEqual(gross, D("20") * 70 + D("20") * D("1.5") * 4)

    def test_income_tax_brackets(self):
        self.assertEqual(calculator.income_tax(D("800")), D("0.00"))
        self.assertEqual(calculator.income_tax(D("1000")), D("0.00"))
        self.assertEqual(calculator.income_tax(D("3000")), D("300.00"))
        self.assertEqual(calculator.income_tax(D("5000")), D("700.00"))

    def test_full_payslip(self):
        fig = calculator.calculate_payslip(D("5000"), pension_opt_in=True, other_deductions=D("120"))
        self.assertEqual(fig.income_tax, D("700.00"))
        self.assertEqual(fig.social, D("250.00"))
        self.assertEqual(fig.pension, D("150.00"))
        self.assertEqual(fig.net, D("3780.00"))

    def test_no_pension_when_not_opted_in(self):
        fig = calculator.calculate_payslip(D("2000"), pension_opt_in=False)
        self.assertEqual(fig.pension, D("0.00"))
        self.assertEqual(fig.net, D("2000") - D("150.00") - D("100.00"))

    def test_money_rounds_half_up(self):
        self.assertEqual(calculator.money(D("2.345")), D("2.35"))
        self.assertEqual(calculator.money(D("2.355")), D("2.36"))


class PayRunWorkflowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.get(email="admin@acme.test")
        self.run = PayRun.objects.get(status=PayRun.Status.DRAFT)

    def test_calculate_creates_payslips_for_active_employees(self):
        count = services.calculate(self.run, self.admin)
        self.run.refresh_from_db()
        self.assertEqual(self.run.status, PayRun.Status.CALCULATED)
        self.assertGreater(count, 0)
        inactive = set(Employee.objects.filter(status=Employee.Status.INACTIVE).values_list("pk", flat=True))
        on_run = set(self.run.payslips.values_list("employee_id", flat=True))
        self.assertFalse(inactive & on_run)

    def test_full_lifecycle_and_lock(self):
        services.calculate(self.run, self.admin)
        services.approve(self.run, self.admin)
        services.mark_paid(self.run, self.admin)
        self.assertTrue(self.run.is_locked)
        with self.assertRaises(ValidationError):
            services.calculate(self.run, self.admin)

    def test_cannot_approve_draft(self):
        with self.assertRaises(ValidationError):
            services.approve(self.run, self.admin)

    def test_payrun_pages(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("payroll:payrun_list")).status_code, 200)
        resp = self.client.post(reverse("payroll:payrun_calculate", args=[self.run.pk]), follow=True)
        self.assertContains(resp, "Calculated")
        payslip = self.run.payslips.first()
        self.assertEqual(self.client.get(reverse("payroll:payslip_detail", args=[payslip.pk])).status_code, 200)
        csv_resp = self.client.get(reverse("payroll:payslip_csv", args=[payslip.pk]))
        self.assertEqual(csv_resp["Content-Type"], "text/csv")
        self.assertIn(b"Net pay", csv_resp.content)

    def test_employee_cannot_open_pay_runs(self):
        self.client.force_login(User.objects.get(email="employee@acme.test"))
        self.assertEqual(self.client.get(reverse("payroll:payrun_list")).status_code, 403)


class ReportTests(TestCase):
    def test_report_and_csv(self):
        self.client.force_login(User.objects.get(email="manager@acme.test"))
        params = {"date_from": "2000-01-01", "date_to": date.today().isoformat()}
        resp = self.client.get(reverse("payroll:report"), params)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, Department.objects.get(code="ENG").name)
        csv_resp = self.client.get(reverse("payroll:report_csv"), params)
        self.assertTrue(csv_resp.content.startswith(b"Department,Employees,Gross"))
