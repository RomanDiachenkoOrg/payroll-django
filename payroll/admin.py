from django.contrib import admin

from .models import PayrollSettings, PayRun, Payslip, TaxBracket


@admin.register(TaxBracket)
class TaxBracketAdmin(admin.ModelAdmin):
    list_display = ("lower", "upper", "rate")


@admin.register(PayrollSettings)
class PayrollSettingsAdmin(admin.ModelAdmin):
    list_display = ("company_name", "social_rate", "pension_rate", "pay_day", "currency")

    def has_add_permission(self, request):
        return not PayrollSettings.objects.exists()


class PayslipInline(admin.TabularInline):
    model = Payslip
    extra = 0
    fields = ("employee", "gross", "income_tax", "social", "pension", "other_deductions", "net")
    readonly_fields = fields
    can_delete = False


@admin.register(PayRun)
class PayRunAdmin(admin.ModelAdmin):
    list_display = ("__str__", "period_start", "period_end", "pay_date", "status")
    list_filter = ("status",)
    inlines = [PayslipInline]


@admin.register(Payslip)
class PayslipAdmin(admin.ModelAdmin):
    list_display = ("employee", "pay_run", "gross", "net")
    list_filter = ("pay_run",)
    search_fields = ("employee__first_name", "employee__last_name")
