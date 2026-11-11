# Acme Payroll (Django)

Payroll & HR web application for a small company: employees and departments,
weekly timesheets with manager approval, monthly pay runs with payslips,
department cost reports and an audit trail. Server-rendered with Django
templates, plus a REST API under `/api/`.

## Tech stack

- Python 3.12+ / Django 5.2 (class-based views, Django forms, templates)
- Django auth with groups & permissions (Admin / Manager / Employee), Django admin site
- Django REST Framework 3.16+ (token and session authentication)
- SQLite
- Bootstrap 5.3 and Chart.js (CDN)

## Prerequisites

- Python **3.12 or newer** (3.12 / 3.13 tested in CI)
- pip
- *or* Docker 24+ if you prefer running the container

## Run it

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate && python manage.py runserver
```

Open http://127.0.0.1:8000 and sign in with one of the demo accounts below.

`migrate` creates the SQLite database (`db.sqlite3`) and loads demo data on the
first run (data migration `payroll/0002_demo_data`). If you ever need to re-seed
an empty database you can also run `python manage.py seed_demo`.
To start over: delete `db.sqlite3` and run `migrate` again.

### With Docker

```bash
docker build -t payroll-django .
docker run --rm -p 8000:8000 payroll-django
```

### Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_DEBUG` | `1` | set to `0` in production |
| `DJANGO_SECRET_KEY` | dev key | secret key |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,0.0.0.0` | comma separated |
| `DJANGO_DB_PATH` | `./db.sqlite3` | SQLite file location |

## Demo accounts

All demo users have the password **`Passw0rd!`**

| Email | Role | Can do |
|---|---|---|
| `admin@acme.test` | Admin | everything, including the Django admin at `/admin/` |
| `manager@acme.test` | Manager (Engineering) | view Engineering employees, approve / reject Engineering timesheets, reports |
| `employee@acme.test` | Employee | own profile and payslips, own timesheets |

Seed data: 5 departments, 25 employees (salaried and hourly, 3 inactive), salary
history, timesheets in every status, two paid pay runs and one draft pay run for
the current month, audit log entries.

## Payroll rules

- Salaried: gross = annual salary / 12
- Hourly: gross = rate x regular hours + rate x 1.5 x overtime hours (overtime = hours over 40 in a week, from approved timesheets)
- Income tax (monthly, progressive): 0 - 1,000: 0 %, 1,000.01 - 4,000: 15 %, above 4,000: 25 % (editable under *Admin > Tax & rates*)
- Social contribution 5 % of gross, pension 3 % of gross if the employee opted in
- Other deductions (health insurance, dental, union dues, parking) per employee
- net = gross - tax - social - pension - other, rounded half-up to cents, USD

## Screens / routes

| Route | Screen | Roles |
|---|---|---|
| `/accounts/login/` | Sign in (POST `/accounts/logout/` to sign out) | all |
| `/` | Dashboard: headcount, last payroll, pending timesheets, next pay date, chart | all (content depends on role) |
| `/employees/` | Employee list: search, department / status filter, sort, pagination | Admin, Manager |
| `/employees/new/`, `/employees/<id>/edit/` | Create / edit employee | Admin |
| `/employees/<id>/` | Employee detail: profile, salary history, payslips, deactivate | Admin, Manager (own dept), the employee |
| `/employees/<id>/raise/` | Add raise (salary history) | Admin |
| `/employees/me/` | Redirects to your own profile | linked users |
| `/departments/` | Departments CRUD (delete blocked while active employees exist) | Admin (Manager read-only) |
| `/timesheets/` | Timesheets with status filter; `/new/`, `/<id>/edit/`, submit, approve, reject | all |
| `/payroll/runs/` | Pay runs: create, calculate, review lines, approve, mark paid (locked) | Admin |
| `/payroll/payslips/<id>/` | Payslip breakdown, `?print=1` print view, `/csv/` export | Admin, the employee (approved / paid runs) |
| `/payroll/reports/` | Payroll cost by department for a date range, CSV export | Admin, Manager |
| `/payroll/settings/` | Tax brackets and contribution rates | Admin |
| `/accounts/users/` | Users list | Admin |
| `/audit/` | Audit log with filters | Admin |
| `/admin/` | Django admin | Admin |

### REST API

Browsable at `/api/`. Authenticate with a session or a token:

```bash
curl -X POST -d "username=admin@acme.test&password=Passw0rd!" http://127.0.0.1:8000/api/auth/token/
curl -H "Authorization: Token <token>" http://127.0.0.1:8000/api/employees/?status=active
```

| Endpoint | Notes |
|---|---|
| `GET /api/me/` | current user and role |
| `/api/departments/` | CRUD (write: Admin; delete returns 409 with active employees) |
| `/api/employees/` | list/retrieve/create/update, `?department=`, `?status=`, `?search=`; `POST /api/employees/<id>/deactivate/` |
| `/api/timesheets/` | read; `POST .../submit/`, `.../approve/`, `.../reject/` (`{"reason": "..."}`) |
| `/api/payruns/` | Admin; `POST .../calculate/`, `.../approve/`, `.../mark-paid/`; `GET .../payslips/` |
| `/api/payslips/` | Admin: all; Employee: own released payslips |

## Project structure

```
config/        settings, root URLconf, WSGI/ASGI
accounts/      custom User (email login), roles/groups, login views, users list
hr/            Department, Employee, SalaryHistory, deductions; employee & department screens
timesheets/    weekly Timesheet + entries, submit/approve/reject workflow
payroll/       calculator (pure functions), PayRun/Payslip, services, reports, settings, demo seed
audit/         AuditLog model and list view
dashboard/     dashboard view, template tags
api/           DRF serializers, viewsets, permissions, URLs
templates/     Django templates (Bootstrap 5)
static/        CSS and JavaScript
```

## Tests

```bash
python manage.py test
```

Tests use Django's `TestCase` / DRF's `APITestCase` and run against a fresh SQLite
test database (which includes the demo data). CI runs them on every push via
GitHub Actions (`.github/workflows/ci.yml`).
