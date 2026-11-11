from django.contrib import admin

from .models import Department, DeductionType, Employee, EmployeeDeduction, SalaryHistory


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "active_employee_count")
    search_fields = ("name", "code")


class SalaryHistoryInline(admin.TabularInline):
    model = SalaryHistory
    extra = 0
    readonly_fields = ("created_at", "created_by")


class EmployeeDeductionInline(admin.TabularInline):
    model = EmployeeDeduction
    extra = 0


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_no", "full_name", "email", "department", "pay_type", "status", "hire_date")
    list_filter = ("status", "pay_type", "department")
    search_fields = ("first_name", "last_name", "email", "employee_no")
    readonly_fields = ("employee_no", "created_at", "updated_at")
    inlines = [SalaryHistoryInline, EmployeeDeductionInline]
    autocomplete_fields = ("user",)


@admin.register(DeductionType)
class DeductionTypeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "default_amount", "is_active")
