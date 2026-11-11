from django import forms

from accounts.models import User

from .models import AuditLog


class AuditLogFilterForm(forms.Form):
    action = forms.ChoiceField(
        required=False, choices=[("", "All actions")] + list(AuditLog.Action.choices)
    )
    user = forms.ModelChoiceField(
        required=False, queryset=User.objects.all(), empty_label="All users"
    )
    date_from = forms.DateField(
        required=False, label="From", widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        required=False, label="To", widget=forms.DateInput(attrs={"type": "date"})
    )
    q = forms.CharField(required=False, label="Search")
