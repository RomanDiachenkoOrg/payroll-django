from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, FormView, ListView, UpdateView

from audit.models import AuditLog

from . import services
from .forms import RejectForm, TimesheetFilterForm, TimesheetForm
from .models import Timesheet


class TimesheetListView(LoginRequiredMixin, ListView):
    template_name = "timesheets/timesheet_list.html"
    context_object_name = "timesheets"
    paginate_by = 15

    def get_queryset(self):
        qs = services.timesheets_visible_to(self.request.user).prefetch_related("entries")
        self.filter_form = TimesheetFilterForm(self.request.GET or None)
        if self.filter_form.is_valid() and self.filter_form.cleaned_data["status"]:
            qs = qs.filter(status=self.filter_form.cleaned_data["status"])
        return qs.order_by("-week_start", "employee__last_name")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_form"] = self.filter_form
        ctx["can_create"] = self.request.user.is_admin or self.request.user.employee_profile is not None
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class TimesheetAccessMixin(LoginRequiredMixin):
    def get_queryset(self):
        return services.timesheets_visible_to(self.request.user)


class TimesheetDetailView(TimesheetAccessMixin, DetailView):
    template_name = "timesheets/timesheet_detail.html"
    context_object_name = "timesheet"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ts = self.object
        ctx["can_edit"] = services.can_edit(self.request.user, ts)
        ctx["can_review"] = services.can_review(self.request.user, ts)
        ctx["reject_form"] = RejectForm()
        return ctx


class TimesheetCreateView(LoginRequiredMixin, CreateView):
    model = Timesheet
    form_class = TimesheetForm
    template_name = "timesheets/timesheet_form.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_admin and request.user.employee_profile is None:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        today = timezone.localdate()
        return {"week_start": today - timedelta(days=today.weekday())}

    def form_valid(self, form):
        self.object = form.save()
        AuditLog.record(self.request.user, AuditLog.Action.CREATE, self.object, f"Created {self.object}")
        if "submit" in self.request.POST:
            try:
                services.submit(self.object, self.request.user)
                messages.success(self.request, "Timesheet was submitted for approval.")
            except ValidationError as exc:
                messages.warning(self.request, " ".join(exc.messages))
        else:
            messages.success(self.request, "Timesheet was saved as a draft.")
        return redirect(self.object)


class TimesheetUpdateView(TimesheetAccessMixin, UpdateView):
    form_class = TimesheetForm
    template_name = "timesheets/timesheet_form.html"

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if not services.can_edit(self.request.user, obj):
            raise PermissionDenied("This timesheet can no longer be edited.")
        return obj

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        self.object = form.save()
        AuditLog.record(self.request.user, AuditLog.Action.UPDATE, self.object, f"Updated {self.object}")
        if "submit" in self.request.POST:
            try:
                services.submit(self.object, self.request.user)
                messages.success(self.request, "Timesheet was submitted for approval.")
            except ValidationError as exc:
                messages.warning(self.request, " ".join(exc.messages))
        else:
            messages.success(self.request, "Timesheet was saved.")
        return redirect(self.object)


class TimesheetSubmitView(LoginRequiredMixin, View):
    def post(self, request, pk):
        ts = get_object_or_404(services.timesheets_visible_to(request.user), pk=pk)
        try:
            services.submit(ts, request.user)
            messages.success(request, "Timesheet was submitted for approval.")
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        return redirect(ts)


class TimesheetApproveView(LoginRequiredMixin, View):
    def post(self, request, pk):
        ts = get_object_or_404(services.timesheets_visible_to(request.user), pk=pk)
        services.approve(ts, request.user)
        messages.success(request, f"Timesheet of {ts.employee} was approved.")
        return redirect("timesheets:list")


class TimesheetRejectView(LoginRequiredMixin, FormView):
    form_class = RejectForm
    template_name = "timesheets/timesheet_reject.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.timesheet = get_object_or_404(services.timesheets_visible_to(request.user), pk=kwargs["pk"])
        if not services.can_review(request.user, self.timesheet):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        services.reject(self.timesheet, self.request.user, form.cleaned_data["reason"])
        messages.success(self.request, f"Timesheet of {self.timesheet.employee} was rejected.")
        return redirect("timesheets:list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["timesheet"] = self.timesheet
        return ctx
