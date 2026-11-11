from django.urls import path

from . import views

app_name = "timesheets"

urlpatterns = [
    path("", views.TimesheetListView.as_view(), name="list"),
    path("new/", views.TimesheetCreateView.as_view(), name="create"),
    path("<int:pk>/", views.TimesheetDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.TimesheetUpdateView.as_view(), name="update"),
    path("<int:pk>/submit/", views.TimesheetSubmitView.as_view(), name="submit"),
    path("<int:pk>/approve/", views.TimesheetApproveView.as_view(), name="approve"),
    path("<int:pk>/reject/", views.TimesheetRejectView.as_view(), name="reject"),
]
