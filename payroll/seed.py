"""Demo data for a fresh installation.

Used by the ``0002_demo_data`` migration (with the historical app registry) and
by ``manage.py seed_demo`` (with the live registry), so only plain model
managers and fields are used here - no custom model methods.
"""
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth.hashers import make_password

from . import calculator

DEMO_PASSWORD = "Passw0rd!"

DEPARTMENTS = [
    ("Engineering", "ENG", "Product development, infrastructure and support."),
    ("Finance", "FIN", "Accounting, payroll and treasury."),
    ("Sales", "SAL", "New business and account management."),
    ("Operations", "OPS", "Warehouse, logistics and facilities."),
    ("HR", "HR", "People operations, recruiting and benefits."),
]

# first, last, dept, title, pay type (S/H), amount (annual / hourly), hire date,
# active?, pension?, email (None = first.last@acme.test)
EMPLOYEES = [
    ("Ava", "Thompson", "HR", "HR Director", "S", "98000", "2016-03-01", True, True, "admin@acme.test"),
    ("Marcus", "Reed", "ENG", "Engineering Manager", "S", "132000", "2017-06-12", True, True, "manager@acme.test"),
    ("Emily", "Carter", "ENG", "Software Engineer", "S", "96000", "2021-09-01", True, False, "employee@acme.test"),
    ("Daniel", "Kim", "ENG", "Senior Software Engineer", "S", "118000", "2019-02-18", True, True, None),
    ("Sofia", "Rossi", "ENG", "DevOps Engineer", "S", "104500", "2020-05-04", True, True, None),
    ("Noah", "Bennett", "ENG", "Support Technician", "H", "31.00", "2022-01-10", True, False, None),
    ("Liam", "O'Connor", "ENG", "Junior Developer", "S", "45600", "2024-02-01", True, False, None),
    ("Hannah", "Schmidt", "ENG", "Frontend Developer", "S", "88000", "2018-11-05", False, True, None),
    ("Olivia", "Brown", "FIN", "Finance Manager", "S", "112000", "2015-08-17", True, True, None),
    ("Ethan", "Walker", "FIN", "Payroll Specialist", "S", "64000", "2019-10-01", True, True, None),
    ("Mia", "Lopez", "FIN", "Accounts Payable Clerk", "S", "11400", "2023-04-03", True, False, None),
    ("James", "Wilson", "FIN", "Financial Analyst", "S", "72500", "2022-07-18", True, False, None),
    ("Isabella", "Martin", "SAL", "Sales Director", "S", "125000", "2016-01-11", True, True, None),
    ("Benjamin", "Clark", "SAL", "Account Executive", "S", "68000", "2020-03-16", True, False, None),
    ("Charlotte", "Lewis", "SAL", "Account Executive", "S", "66500", "2021-06-07", True, True, None),
    ("Lucas", "Young", "SAL", "Sales Development Rep", "H", "24.00", "2023-09-04", True, False, None),
    ("Amelia", "Hall", "SAL", "Inside Sales Rep", "H", "22.50", "2019-04-22", False, False, None),
    ("Henry", "Allen", "OPS", "Operations Manager", "S", "86000", "2017-09-25", True, True, None),
    ("Luis", "Garcia", "OPS", "Warehouse Associate", "H", "21.75", "2020-08-10", True, True, None),
    ("Grace", "King", "OPS", "Forklift Operator", "H", "24.80", "2018-05-14", True, False, None),
    ("Samuel", "Wright", "OPS", "Logistics Coordinator", "H", "27.40", "2021-02-01", True, True, None),
    ("Zoe", "Scott", "OPS", "Facilities Technician", "H", "26.10", "2022-10-03", True, False, None),
    ("Jack", "Green", "OPS", "Warehouse Associate", "H", "20.90", "2023-03-20", False, False, None),
    ("Chloe", "Adams", "HR", "Recruiter", "S", "61000", "2021-11-15", True, True, None),
    ("William", "Baker", "HR", "HR Generalist", "S", "58500", "2020-01-06", True, False, None),
]

DEDUCTION_TYPES = [
    ("HEALTH", "Health insurance", "120.00"),
    ("DENTAL", "Dental plan", "25.00"),
    ("UNION", "Union dues", "15.00"),
    ("PARKING", "Parking permit", "40.00"),
]

# hours Monday..Sunday
WEEK_PATTERNS = [
    [8, 8, 8, 8, 8, 0, 0],
    [9, 9, 9, 8, 8, 4, 0],
    [8, 8, 8, 8, 8, 0, 0],
    [7.5, 7.5, 7.5, 7.5, 6, 0, 0],
    [10, 10, 9, 9, 8, 0, 0],
]


def _month_start(d, months_back):
    year, month = d.year, d.month - months_back
    while month < 1:
        month += 12
        year -= 1
    return date(year, month, 1)


def _month_end(start):
    nxt = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return nxt - timedelta(days=1)


def _mondays(start, end):
    d = start + timedelta(days=(7 - start.weekday()) % 7)
    while d <= end:
        yield d
        d += timedelta(days=7)


def _aware(d, hour=9):
    return datetime.combine(d, time(hour, 0), tzinfo=dt_timezone.utc)


def load_demo_data(apps, today=None):
    Department = apps.get_model("hr", "Department")
    if Department.objects.exists():
        return False

    today = today or date.today()
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("accounts", "User")
    Employee = apps.get_model("hr", "Employee")
    SalaryHistory = apps.get_model("hr", "SalaryHistory")
    DeductionType = apps.get_model("hr", "DeductionType")
    EmployeeDeduction = apps.get_model("hr", "EmployeeDeduction")
    Timesheet = apps.get_model("timesheets", "Timesheet")
    TimesheetEntry = apps.get_model("timesheets", "TimesheetEntry")
    TaxBracket = apps.get_model("payroll", "TaxBracket")
    PayrollSettings = apps.get_model("payroll", "PayrollSettings")
    PayRun = apps.get_model("payroll", "PayRun")
    Payslip = apps.get_model("payroll", "Payslip")
    AuditLog = apps.get_model("audit", "AuditLog")

    # --- settings & reference data ---------------------------------------------
    PayrollSettings.objects.get_or_create(pk=1)
    for b in calculator.DEFAULT_BRACKETS:
        TaxBracket.objects.create(lower=b.lower, upper=b.upper, rate=b.rate)
    deduction_types = {
        code: DeductionType.objects.create(code=code, name=name, default_amount=Decimal(amount))
        for code, name, amount in DEDUCTION_TYPES
    }

    # --- users -----------------------------------------------------------------
    groups = {name: Group.objects.get_or_create(name=name)[0] for name in ("Admin", "Manager", "Employee")}
    password = make_password(DEMO_PASSWORD)
    users = {}
    for email, first, last, group, staff in [
        ("admin@acme.test", "Ava", "Thompson", "Admin", True),
        ("manager@acme.test", "Marcus", "Reed", "Manager", False),
        ("employee@acme.test", "Emily", "Carter", "Employee", False),
    ]:
        user = User.objects.create(
            email=email, first_name=first, last_name=last, password=password,
            is_staff=staff, is_superuser=staff, is_active=True,
        )
        user.groups.add(groups[group])
        users[email] = user
    admin = users["admin@acme.test"]

    # --- departments & employees ---------------------------------------------
    depts = {
        code: Department.objects.create(name=name, code=code, description=desc)
        for name, code, desc in DEPARTMENTS
    }
    employees = []
    for idx, (first, last, dept, title, kind, amount, hired, active, pension, email) in enumerate(EMPLOYEES):
        hire_date = date.fromisoformat(hired)
        email = email or f"{first}.{last}@acme.test".lower().replace("'", "")
        amount = Decimal(amount)
        emp = Employee.objects.create(
            employee_no=f"E{1001 + idx:04d}",
            first_name=first,
            last_name=last,
            email=email,
            phone=f"+1 555 01{idx:02d}",
            department=depts[dept],
            job_title=title,
            pay_type="HOURLY" if kind == "H" else "SALARIED",
            annual_salary=None if kind == "H" else amount,
            hourly_rate=amount if kind == "H" else None,
            hire_date=hire_date,
            status="ACTIVE" if active else "INACTIVE",
            termination_date=None if active else _month_start(today, 4) + timedelta(days=13),
            pension_opt_in=pension,
            user=users.get(email),
        )
        employees.append(emp)

        # salary history: starting pay plus raises for longer-serving staff
        years = today.year - hire_date.year
        steps = min(max(years - 1, 0), 3)
        start_amount = amount * (Decimal("0.94") ** steps)
        history = [(hire_date, start_amount, "Starting pay")]
        for s in range(1, steps + 1):
            history.append(
                (date(today.year - (steps - s) - 1, 4, 1), start_amount * (Decimal("1.0638") ** s), "Annual review")
            )
        history[-1] = (history[-1][0], amount, history[-1][2])
        for eff, amt, reason in history:
            SalaryHistory.objects.create(
                employee=emp,
                effective_date=eff,
                annual_salary=None if kind == "H" else calculator.money(amt),
                hourly_rate=calculator.money(amt) if kind == "H" else None,
                reason=reason,
                created_by=admin,
            )

        # deductions
        if idx % 2 == 0:
            EmployeeDeduction.objects.create(employee=emp, deduction_type=deduction_types["HEALTH"], amount=Decimal("120.00"))
        if idx % 5 == 1:
            EmployeeDeduction.objects.create(employee=emp, deduction_type=deduction_types["DENTAL"], amount=Decimal("25.00"))
        if kind == "H" and dept == "OPS":
            EmployeeDeduction.objects.create(employee=emp, deduction_type=deduction_types["UNION"], amount=Decimal("15.00"))
        if idx in (3, 12, 17):
            EmployeeDeduction.objects.create(employee=emp, deduction_type=deduction_types["PARKING"], amount=Decimal("40.00"))

    by_email = {e.email: e for e in employees}

    # --- timesheets ------------------------------------------------------------
    first_month = _month_start(today, 2)
    current_month = _month_start(today, 0)
    last_monday = today - timedelta(days=today.weekday() + 7)
    hours_by_emp = {}

    def add_timesheet(emp, monday, status, pattern, reason=""):
        ts = Timesheet.objects.create(
            employee=emp,
            week_start=monday,
            status=status,
            submitted_at=_aware(monday + timedelta(days=5)) if status != "DRAFT" else None,
            reviewed_by=users["manager@acme.test"] if status in ("APPROVED", "REJECTED") else None,
            reviewed_at=_aware(monday + timedelta(days=7)) if status in ("APPROVED", "REJECTED") else None,
            rejection_reason=reason,
        )
        for i, h in enumerate(pattern):
            TimesheetEntry.objects.create(timesheet=ts, date=monday + timedelta(days=i), hours=Decimal(str(h)))
        if status == "APPROVED":
            hours_by_emp.setdefault(emp.pk, []).append((monday, sum(Decimal(str(h)) for h in pattern)))
        return ts

    rotation = ["APPROVED", "SUBMITTED", "DRAFT", "REJECTED"]
    hourly = [e for e in employees if e.pay_type == "HOURLY" and e.status == "ACTIVE"]
    for n, emp in enumerate(hourly):
        for w, monday in enumerate(_mondays(first_month, last_monday)):
            pattern = WEEK_PATTERNS[(n + w) % len(WEEK_PATTERNS)]
            if monday < current_month:
                add_timesheet(emp, monday, "APPROVED", pattern)
            else:
                status = rotation[(n + w) % len(rotation)]
                reason = "Saturday hours were not pre-approved." if status == "REJECTED" else ""
                add_timesheet(emp, monday, status, pattern, reason)

    emily = by_email["employee@acme.test"]
    add_timesheet(emily, last_monday - timedelta(days=7), "APPROVED", WEEK_PATTERNS[0])
    add_timesheet(emily, last_monday, "SUBMITTED", WEEK_PATTERNS[2])
    add_timesheet(emily, last_monday + timedelta(days=7), "DRAFT", [8, 8, 0, 0, 0, 0, 0])

    # --- pay runs --------------------------------------------------------------
    deductions_by_emp = {}
    for d in EmployeeDeduction.objects.all():
        deductions_by_emp[d.employee_id] = deductions_by_emp.get(d.employee_id, Decimal("0")) + d.amount

    for months_back in (2, 1):
        start = _month_start(today, months_back)
        end = _month_end(start)
        run = PayRun.objects.create(
            period_start=start,
            period_end=end,
            pay_date=start.replace(day=28),
            status="PAID",
            created_by=admin,
            calculated_at=_aware(start.replace(day=25)),
            approved_by=admin,
            approved_at=_aware(start.replace(day=26)),
            paid_at=_aware(start.replace(day=28)),
        )
        for emp in employees:
            if emp.status != "ACTIVE" or emp.hire_date > end:
                continue
            regular = overtime = Decimal("0")
            if emp.pay_type == "HOURLY":
                weeks = [h for (m, h) in hours_by_emp.get(emp.pk, []) if start <= m <= end]
                regular, overtime = calculator.hourly_hours(weeks)
                gross = calculator.hourly_gross(emp.hourly_rate, weeks)
            else:
                gross = calculator.salaried_gross(emp.annual_salary)
            if gross <= 0:
                continue
            fig = calculator.calculate_payslip(gross, emp.pension_opt_in, deductions_by_emp.get(emp.pk, 0))
            Payslip.objects.create(
                pay_run=run, employee=emp, department_name=emp.department.name, pay_type=emp.pay_type,
                annual_salary=emp.annual_salary, hourly_rate=emp.hourly_rate,
                regular_hours=regular, overtime_hours=overtime,
                gross=fig.gross, income_tax=fig.income_tax, social=fig.social, pension=fig.pension,
                other_deductions=fig.other_deductions, net=fig.net,
            )

    PayRun.objects.create(
        period_start=current_month,
        period_end=_month_end(current_month),
        pay_date=current_month.replace(day=28),
        status="DRAFT",
        created_by=admin,
        notes="Monthly payroll",
    )

    # --- audit trail -----------------------------------------------------------
    entries = [
        (_month_start(today, 3), "admin@acme.test", "CREATE", "Department", "Created department Engineering"),
        (_month_start(today, 3) + timedelta(days=2), "admin@acme.test", "CREATE", "Employee", "Created employee Liam O'Connor"),
        (_month_start(today, 2) + timedelta(days=24), "admin@acme.test", "CALCULATE", "PayRun", "Calculated pay run"),
        (_month_start(today, 2) + timedelta(days=27), "admin@acme.test", "PAY", "PayRun", "Marked pay run as paid"),
        (_month_start(today, 1) + timedelta(days=3), "manager@acme.test", "APPROVE", "Timesheet", "Approved timesheet of Noah Bennett"),
        (_month_start(today, 1) + timedelta(days=10), "admin@acme.test", "UPDATE", "Employee", "Updated: job_title"),
        (_month_start(today, 1) + timedelta(days=27), "admin@acme.test", "PAY", "PayRun", "Marked pay run as paid"),
        (today - timedelta(days=2), "employee@acme.test", "SUBMIT", "Timesheet", "Submitted timesheet"),
        (today - timedelta(days=1), "manager@acme.test", "LOGIN", "User", "Signed in"),
    ]
    for when, email, action, entity, details in entries:
        log = AuditLog.objects.create(user=users[email], action=action, entity=entity, entity_id="", details=details)
        AuditLog.objects.filter(pk=log.pk).update(timestamp=_aware(when, 10))
    return True
