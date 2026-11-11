from datetime import date

from rest_framework import serializers

from hr.models import Department, Employee, SalaryHistory
from payroll.models import PayRun, Payslip
from timesheets.models import Timesheet, TimesheetEntry


class DepartmentSerializer(serializers.ModelSerializer):
    active_employees = serializers.IntegerField(source="active_employee_count", read_only=True)

    class Meta:
        model = Department
        fields = ["id", "name", "code", "description", "active_employees"]


class SalaryHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SalaryHistory
        fields = ["id", "effective_date", "annual_salary", "hourly_rate", "reason"]


class EmployeeSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Employee
        fields = [
            "id", "employee_no", "first_name", "last_name", "full_name", "email", "phone",
            "department", "department_name", "job_title", "pay_type", "annual_salary",
            "hourly_rate", "hire_date", "termination_date", "status", "pension_opt_in",
        ]
        read_only_fields = ["employee_no", "termination_date"]

    def validate_hire_date(self, value):
        if value > date.today():
            raise serializers.ValidationError("Hire date cannot be in the future.")
        return value

    def validate(self, attrs):
        pay_type = attrs.get("pay_type", getattr(self.instance, "pay_type", None))
        salary = attrs.get("annual_salary", getattr(self.instance, "annual_salary", None))
        rate = attrs.get("hourly_rate", getattr(self.instance, "hourly_rate", None))
        if pay_type == Employee.PayType.SALARIED and (salary is None or salary <= 0):
            raise serializers.ValidationError({"annual_salary": "Salary must be greater than 0."})
        if pay_type == Employee.PayType.HOURLY and (rate is None or rate <= 0):
            raise serializers.ValidationError({"hourly_rate": "Hourly rate must be greater than 0."})
        return attrs


class EmployeeDetailSerializer(EmployeeSerializer):
    salary_history = SalaryHistorySerializer(many=True, read_only=True)

    class Meta(EmployeeSerializer.Meta):
        fields = EmployeeSerializer.Meta.fields + ["salary_history"]


class TimesheetEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = TimesheetEntry
        fields = ["date", "hours"]


class TimesheetSerializer(serializers.ModelSerializer):
    entries = TimesheetEntrySerializer(many=True, read_only=True)
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    total_hours = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)
    overtime_hours = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)

    class Meta:
        model = Timesheet
        fields = [
            "id", "employee", "employee_name", "week_start", "status", "notes", "total_hours",
            "overtime_hours", "submitted_at", "reviewed_at", "rejection_reason", "entries",
        ]
        read_only_fields = fields


class PayslipSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    period_start = serializers.DateField(source="pay_run.period_start", read_only=True)
    period_end = serializers.DateField(source="pay_run.period_end", read_only=True)

    class Meta:
        model = Payslip
        fields = [
            "id", "pay_run", "employee", "employee_name", "department_name", "period_start",
            "period_end", "pay_type", "regular_hours", "overtime_hours", "gross", "income_tax",
            "social", "pension", "other_deductions", "net",
        ]
        read_only_fields = fields


class PayRunSerializer(serializers.ModelSerializer):
    totals = serializers.SerializerMethodField()

    class Meta:
        model = PayRun
        fields = [
            "id", "period_start", "period_end", "pay_date", "status", "notes",
            "calculated_at", "approved_at", "paid_at", "totals",
        ]
        read_only_fields = ["status", "calculated_at", "approved_at", "paid_at"]

    def get_totals(self, obj):
        return {k: str(v) for k, v in obj.totals().items()}

    def validate(self, attrs):
        start, end = attrs.get("period_start"), attrs.get("period_end")
        if start and end and end < start:
            raise serializers.ValidationError({"period_end": "Period end must be on or after the start."})
        if start and end:
            overlapping = PayRun.objects.filter(period_start__lte=end, period_end__gte=start)
            if self.instance:
                overlapping = overlapping.exclude(pk=self.instance.pk)
            if overlapping.exists():
                raise serializers.ValidationError("Another pay run already covers part of this period.")
        return attrs
