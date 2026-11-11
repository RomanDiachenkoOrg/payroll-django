from django.views.generic import ListView

from accounts.mixins import AdminRequiredMixin

from .forms import AuditLogFilterForm
from .models import AuditLog


class AuditLogListView(AdminRequiredMixin, ListView):
    model = AuditLog
    template_name = "audit/auditlog_list.html"
    context_object_name = "entries"
    paginate_by = 25

    def get_queryset(self):
        qs = AuditLog.objects.select_related("user")
        self.filter_form = AuditLogFilterForm(self.request.GET or None)
        if self.filter_form.is_valid():
            data = self.filter_form.cleaned_data
            if data["action"]:
                qs = qs.filter(action=data["action"])
            if data["user"]:
                qs = qs.filter(user=data["user"])
            if data["date_from"]:
                qs = qs.filter(timestamp__date__gte=data["date_from"])
            if data["date_to"]:
                qs = qs.filter(timestamp__date__lte=data["date_to"])
            if data["q"]:
                qs = qs.filter(details__icontains=data["q"])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_form"] = self.filter_form
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx
