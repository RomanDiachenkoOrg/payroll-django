from datetime import date, timedelta

from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from payroll.models import PayRun


class ApiAuthTests(APITestCase):
    def test_token_endpoint(self):
        resp = self.client.post(reverse("api-token"), {"username": "admin@acme.test", "password": "Passw0rd!"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("token", resp.data)

    def test_requires_authentication(self):
        self.assertEqual(self.client.get("/api/employees/").status_code, 401)

    def test_token_authentication(self):
        token = Token.objects.create(user=User.objects.get(email="admin@acme.test"))
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        resp = self.client.get("/api/me/")
        self.assertEqual(resp.data["role"], "Admin")


class ApiResourceTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.get(email="admin@acme.test")
        self.employee = User.objects.get(email="employee@acme.test")

    def test_employee_list_filters(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get("/api/employees/", {"status": "inactive"})
        self.assertTrue(resp.data["count"] > 0)
        self.assertTrue(all(e["status"] == "INACTIVE" for e in resp.data["results"]))

    def test_api_rejects_future_hire_date(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post(
            "/api/employees/",
            {
                "first_name": "Api", "last_name": "User", "email": "api.user@acme.test",
                "job_title": "Analyst", "pay_type": "SALARIED", "annual_salary": "40000",
                "hire_date": (date.today() + timedelta(days=30)).isoformat(),
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("hire_date", resp.data)

    def test_employee_sees_only_own_records(self):
        self.client.force_authenticate(self.employee)
        resp = self.client.get("/api/employees/")
        self.assertEqual(resp.data["count"], 1)
        resp = self.client.get("/api/payslips/")
        ids = {p["employee"] for p in resp.data["results"]}
        self.assertEqual(ids, {self.employee.employee.pk})

    def test_employee_cannot_access_payruns(self):
        self.client.force_authenticate(self.employee)
        self.assertEqual(self.client.get("/api/payruns/").status_code, 403)

    def test_payrun_calculate_action(self):
        self.client.force_authenticate(self.admin)
        run = PayRun.objects.get(status="DRAFT")
        resp = self.client.post(f"/api/payruns/{run.pk}/calculate/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "CALCULATED")

    def test_department_delete_conflict(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.delete("/api/departments/1/")
        self.assertEqual(resp.status_code, 409)
