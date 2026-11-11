from django import forms
from django.contrib.auth.forms import AuthenticationForm


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )

    error_messages = {
        "invalid_login": "Invalid email or password.",
        "inactive": "This account is disabled.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()
