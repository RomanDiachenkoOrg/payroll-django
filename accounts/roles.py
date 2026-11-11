"""Role names map 1:1 to auth groups."""

ADMIN = "Admin"
MANAGER = "Manager"
EMPLOYEE = "Employee"

ALL_ROLES = (ADMIN, MANAGER, EMPLOYEE)

# Permissions granted to each group (app_label.codename).
# Admin receives every permission of the project apps.
GROUP_PERMISSIONS = {
    MANAGER: [
        "hr.view_employee",
        "hr.view_department",
        "hr.view_salaryhistory",
        "timesheets.view_timesheet",
        "timesheets.approve_timesheet",
        "payroll.view_reports",
    ],
    EMPLOYEE: [
        "timesheets.view_timesheet",
        "timesheets.add_timesheet",
        "timesheets.change_timesheet",
        "payroll.view_payslip",
    ],
}

PROJECT_APPS = ("accounts", "audit", "hr", "timesheets", "payroll")
