from datetime import date

from django import forms
from django.core.exceptions import ValidationError
from django.forms import modelformset_factory

from hr.forms import DateInput

from .models import PayrollSettings, PayRun, TaxBracket


class PayRunForm(forms.ModelForm):
    class Meta:
        model = PayRun
        fields = ["period_start", "period_end", "pay_date", "notes"]
        widgets = {
            "period_start": DateInput(),
            "period_end": DateInput(),
            "pay_date": DateInput(),
        }

    def clean(self):
        cleaned = super().clean()
        start, end, pay_date = cleaned.get("period_start"), cleaned.get("period_end"), cleaned.get("pay_date")
        if start and end:
            if end < start:
                self.add_error("period_end", "Period end must be on or after the period start.")
            elif PayRun.objects.filter(period_start__lte=end, period_end__gte=start).exists():
                raise ValidationError("Another pay run already covers part of this period.")
        if start and pay_date and pay_date < start:
            self.add_error("pay_date", "Pay date cannot be before the period start.")
        return cleaned


class ReportForm(forms.Form):
    date_from = forms.DateField(label="From", widget=DateInput())
    date_to = forms.DateField(label="To", widget=DateInput())

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("date_from") and cleaned.get("date_to") and cleaned["date_to"] < cleaned["date_from"]:
            raise ValidationError("'To' must be on or after 'From'.")
        return cleaned

    @staticmethod
    def default_range(today):
        return {"date_from": date(today.year, 1, 1), "date_to": today}


class PayrollSettingsForm(forms.ModelForm):
    class Meta:
        model = PayrollSettings
        fields = ["company_name", "social_rate", "pension_rate", "pay_day", "currency"]


class TaxBracketForm(forms.ModelForm):
    class Meta:
        model = TaxBracket
        fields = ["lower", "upper", "rate"]

    def clean(self):
        cleaned = super().clean()
        lower, upper = cleaned.get("lower"), cleaned.get("upper")
        if lower is not None and upper is not None and upper <= lower:
            self.add_error("upper", "Upper bound must be greater than the lower bound.")
        return cleaned


TaxBracketFormSet = modelformset_factory(TaxBracket, form=TaxBracketForm, extra=1, can_delete=True)
