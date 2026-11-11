from django.contrib import admin

from .models import Timesheet, TimesheetEntry


class TimesheetEntryInline(admin.TabularInline):
    model = TimesheetEntry
    extra = 0


@admin.register(Timesheet)
class TimesheetAdmin(admin.ModelAdmin):
    list_display = ("employee", "week_start", "status", "total_hours", "reviewed_by")
    list_filter = ("status", "employee__department")
    search_fields = ("employee__first_name", "employee__last_name")
    date_hierarchy = "week_start"
    inlines = [TimesheetEntryInline]
