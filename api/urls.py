from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("departments", views.DepartmentViewSet, basename="department")
router.register("employees", views.EmployeeViewSet, basename="employee")
router.register("timesheets", views.TimesheetViewSet, basename="timesheet")
router.register("payruns", views.PayRunViewSet, basename="payrun")
router.register("payslips", views.PayslipViewSet, basename="payslip")

urlpatterns = [
    path("auth/token/", obtain_auth_token, name="api-token"),
    path("auth/", include("rest_framework.urls", namespace="rest_framework")),
    path("me/", views.me, name="api-me"),
    path("", include(router.urls)),
]
