from django.urls import path

from . import views

app_name = "hr"

urlpatterns = [
    path("employees/", views.EmployeeListView.as_view(), name="employee_list"),
    path("employees/new/", views.EmployeeCreateView.as_view(), name="employee_create"),
    path("employees/me/", views.MyProfileView.as_view(), name="my_profile"),
    path("employees/<int:pk>/", views.EmployeeDetailView.as_view(), name="employee_detail"),
    path("employees/<int:pk>/edit/", views.EmployeeUpdateView.as_view(), name="employee_update"),
    path("employees/<int:pk>/deactivate/", views.EmployeeDeactivateView.as_view(), name="employee_deactivate"),
    path("employees/<int:pk>/reactivate/", views.EmployeeReactivateView.as_view(), name="employee_reactivate"),
    path("employees/<int:pk>/raise/", views.SalaryRaiseView.as_view(), name="salary_raise"),
    path("departments/", views.DepartmentListView.as_view(), name="department_list"),
    path("departments/new/", views.DepartmentCreateView.as_view(), name="department_create"),
    path("departments/<int:pk>/edit/", views.DepartmentUpdateView.as_view(), name="department_update"),
    path("departments/<int:pk>/delete/", views.DepartmentDeleteView.as_view(), name="department_delete"),
]
