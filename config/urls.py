from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Acme Payroll administration"
admin.site.site_title = "Acme Payroll admin"

urlpatterns = [
    path("", include("dashboard.urls")),
    path("accounts/", include("accounts.urls")),
    path("", include("hr.urls")),
    path("timesheets/", include("timesheets.urls")),
    path("payroll/", include("payroll.urls")),
    path("audit/", include("audit.urls")),
    path("api/", include("api.urls")),
    path("admin/", admin.site.urls),
]
