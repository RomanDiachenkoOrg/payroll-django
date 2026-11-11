"""Timesheet workflow: submit / approve / reject."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.roles import ADMIN, MANAGER
from audit.models import AuditLog
from hr.models import Employee

from .models import Timesheet


def timesheets_visible_to(user):
    qs = Timesheet.objects.select_related("employee", "employee__department", "reviewed_by")
    role = user.role
    if role == ADMIN:
        return qs
    if role == MANAGER:
        dept = user.managed_department
        own = user.employee_profile
        if dept is None:
            return qs.none()
        if own is not None:
            return qs.filter(employee__department=dept) | qs.filter(employee=own)
        return qs.filter(employee__department=dept)
    profile = user.employee_profile
    return qs.filter(employee=profile) if profile else qs.none()


def can_edit(user, timesheet):
    if not timesheet.is_editable:
        return False
    if user.role == ADMIN:
        return True
    return user.employee_profile is not None and timesheet.employee_id == user.employee_profile.pk


def can_review(user, timesheet):
    if timesheet.status != Timesheet.Status.SUBMITTED:
        return False
    if not user.has_perm("timesheets.approve_timesheet"):
        return False
    if user.role == ADMIN:
        return True
    own = user.employee_profile
    if own is not None and own.pk == timesheet.employee_id:
        return False  # nobody approves their own hours
    dept = user.managed_department
    return dept is not None and timesheet.employee.department_id == dept.pk


def submit(timesheet, user):
    if not can_edit(user, timesheet):
        raise PermissionDenied("This timesheet cannot be submitted.")
    if timesheet.total_hours <= 0:
        raise ValidationError("Enter at least one hour before submitting.")
    if timesheet.employee.status != Employee.Status.ACTIVE:
        raise ValidationError("Timesheets can only be submitted for active employees.")
    timesheet.status = Timesheet.Status.SUBMITTED
    timesheet.submitted_at = timezone.now()
    timesheet.rejection_reason = ""
    timesheet.save()
    AuditLog.record(user, AuditLog.Action.SUBMIT, timesheet, f"Submitted {timesheet}")


def approve(timesheet, user):
    if not can_review(user, timesheet):
        raise PermissionDenied("You cannot approve this timesheet.")
    timesheet.status = Timesheet.Status.APPROVED
    timesheet.reviewed_by = user
    timesheet.reviewed_at = timezone.now()
    timesheet.save()
    AuditLog.record(user, AuditLog.Action.APPROVE, timesheet, f"Approved {timesheet}")


def reject(timesheet, user, reason):
    if not can_review(user, timesheet):
        raise PermissionDenied("You cannot reject this timesheet.")
    if not reason or not reason.strip():
        raise ValidationError("A reason is required when rejecting a timesheet.")
    timesheet.status = Timesheet.Status.REJECTED
    timesheet.reviewed_by = user
    timesheet.reviewed_at = timezone.now()
    timesheet.rejection_reason = reason.strip()
    timesheet.save()
    AuditLog.record(user, AuditLog.Action.REJECT, timesheet, f"Rejected {timesheet}: {reason.strip()}")
