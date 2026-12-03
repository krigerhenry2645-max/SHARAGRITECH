from decimal import Decimal

from django import forms

from core.constants import COUNTY_CHOICES
from core.forms import StyledFormMixin
from core.utils import normalize_phone


class QuantityForm(forms.Form):
    quantity = forms.DecimalField(min_value=Decimal("0.01"), max_digits=10, decimal_places=2)


class CheckoutForm(StyledFormMixin, forms.Form):
    phone = forms.CharField(max_length=15, label="M-Pesa phone number", help_text="e.g. 0712345678")
    county = forms.ChoiceField(choices=COUNTY_CHOICES, label="Delivery county")
    delivery_address = forms.CharField(max_length=200, label="Delivery address / landmark")

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not phone:
            raise forms.ValidationError("Enter a valid Safaricom number, e.g. 0712345678.")
        return phone