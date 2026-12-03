from decimal import Decimal

from django import forms
from django.conf import settings

from core.forms import StyledFormMixin
from core.utils import normalize_phone


class WithdrawForm(StyledFormMixin, forms.Form):
    amount = forms.DecimalField(min_value=Decimal(str(settings.MIN_WITHDRAWAL)), max_digits=10, decimal_places=0,
                                label="Amount (KES, whole shillings)")
    phone = forms.CharField(max_length=15, label="M-Pesa phone number", help_text="e.g. 0712345678")

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not phone:
            raise forms.ValidationError("Enter a valid Safaricom number, e.g. 0712345678.")
        return phone


class DateRangeForm(StyledFormMixin, forms.Form):
    start = forms.DateField(required=False, widget=forms.DateInput)
    end = forms.DateField(required=False, widget=forms.DateInput)