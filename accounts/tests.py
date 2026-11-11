from django.test import TestCase
from django.urls import reverse

from audit.models import AuditLog

from .models import User


class LoginTests(TestCase):
    def test_login_page_renders(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertContains(resp, "Sign in")

    def test_successful_login_redirects_to_dashboard(self):
        resp = self.client.post(
            reverse("accounts:login"), {"username": "admin@acme.test", "password": "Passw0rd!"}
        )
        self.assertRedirects(resp, reverse("dashboard:home"))
        self.assertTrue(AuditLog.objects.filter(action="LOGIN", user__email="admin@acme.test").exists())

    def test_wrong_password_shows_message(self):
        resp = self.client.post(
            reverse("accounts:login"), {"username": "admin@acme.test", "password": "nope"}
        )
        self.assertContains(resp, "Invalid email or password.")

    def test_invalid_email_format(self):
        resp = self.client.post(reverse("accounts:login"), {"username": "admin", "password": "x"})
        self.assertContains(resp, "Enter a valid email address.")

    def test_logout(self):
        self.client.force_login(User.objects.get(email="employee@acme.test"))
        resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(resp, reverse("accounts:login"))

    def test_anonymous_redirected(self):
        resp = self.client.get(reverse("dashboard:home"))
        self.assertRedirects(resp, reverse("accounts:login") + "?next=/")


class RoleTests(TestCase):
    def test_roles_from_groups(self):
        self.assertEqual(User.objects.get(email="admin@acme.test").role, "Admin")
        self.assertEqual(User.objects.get(email="manager@acme.test").role, "Manager")
        self.assertEqual(User.objects.get(email="employee@acme.test").role, "Employee")

    def test_manager_department(self):
        manager = User.objects.get(email="manager@acme.test")
        self.assertEqual(manager.managed_department.code, "ENG")

    def test_menu_depends_on_role(self):
        self.client.force_login(User.objects.get(email="employee@acme.test"))
        resp = self.client.get(reverse("dashboard:home"))
        self.assertNotContains(resp, "Pay runs")
        self.client.force_login(User.objects.get(email="admin@acme.test"))
        resp = self.client.get(reverse("dashboard:home"))
        self.assertContains(resp, "Pay runs")
        self.assertContains(resp, "Audit log")

    def test_user_list_admin_only(self):
        self.client.force_login(User.objects.get(email="manager@acme.test"))
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)
