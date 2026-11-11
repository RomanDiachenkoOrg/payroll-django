from django.urls import path

from . import views

app_name = "payroll"

urlpatterns = [
    path("runs/", views.PayRunListView.as_view(), name="payrun_list"),
    path("runs/new/", views.PayRunCreateView.as_view(), name="payrun_create"),
    path("runs/<int:pk>/", views.PayRunDetailView.as_view(), name="payrun_detail"),
    path("runs/<int:pk>/calculate/", views.PayRunActionView.as_view(action="calculate"), name="payrun_calculate"),
    path("runs/<int:pk>/approve/", views.PayRunActionView.as_view(action="approve"), name="payrun_approve"),
    path("runs/<int:pk>/pay/", views.PayRunActionView.as_view(action="pay"), name="payrun_pay"),
    path("payslips/<int:pk>/", views.PayslipDetailView.as_view(), name="payslip_detail"),
    path("payslips/<int:pk>/csv/", views.PayslipCSVView.as_view(), name="payslip_csv"),
    path("reports/", views.ReportView.as_view(), name="report"),
    path("reports/csv/", views.ReportCSVView.as_view(), name="report_csv"),
    path("settings/", views.SettingsView.as_view(), name="settings"),
]
