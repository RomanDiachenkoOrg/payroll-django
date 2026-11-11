"""Row-level visibility rules for HR data."""
from accounts.roles import ADMIN, MANAGER

from .models import Employee


def employees_visible_to(user):
    qs = Employee.objects.select_related("department")
    role = user.role
    if role == ADMIN:
        return qs
    if role == MANAGER:
        dept = user.managed_department
        return qs.filter(department=dept) if dept else qs.none()
    profile = user.employee_profile
    return qs.filter(pk=profile.pk) if profile else qs.none()


def can_view_employee(user, employee):
    return employees_visible_to(user).filter(pk=employee.pk).exists()
