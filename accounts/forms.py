from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.validators import RegexValidator

from core.constants import COUNTY_CHOICES
from core.forms import StyledFormMixin, style_form

from .models import BuyerProfile, CustomUser, FarmerActivity, FarmerProfile, FarmingActivity

phone_validator = RegexValidator(r"^(?:\+?254|0)[17]\d{8}$", "Enter a valid Kenyan number, e.g. 0712345678.")


class LoginForm(StyledFormMixin, AuthenticationForm):
    pass


class BaseRegistrationForm(UserCreationForm):
    role = None  # each subclass sets this
    full_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    phone_number = forms.CharField(max_length=15, validators=[phone_validator])

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ("full_name", "username", "email", "phone_number")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_form(self)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        first, _, last = self.cleaned_data["full_name"].strip().partition(" ")
        user.first_name, user.last_name, user.role = first, last, self.role
        user.save()
        self.create_profiles(user)
        return user

    def create_profiles(self, user):
        from farms.models import Farm

        d = self.cleaned_data
        profile = FarmerProfile.objects.create(
            user=user, county=d["county"], sub_county=d["sub_county"], farm_name=d["farm_name"])
        FarmerActivity.objects.bulk_create(
            [FarmerActivity(farmer=profile, activity=a) for a in d["activities"]])
        Farm.objects.create(owner=profile, name=d["farm_name"], county=d["county"], sub_county=d["sub_county"])

class FarmerRegistrationForm(BaseRegistrationForm):
    role = CustomUser.Role.FARMER
    county = forms.ChoiceField(choices=COUNTY_CHOICES)
    sub_county = forms.CharField(max_length=80)
    farm_name = forms.CharField(max_length=120)
    activities = forms.ModelMultipleChoiceField(
        queryset=FarmingActivity.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        label="Farming activities",
        help_text="Select every enterprise you run. You can add more later.",
    )

    def create_profiles(self, user):
        d = self.cleaned_data
        profile = FarmerProfile.objects.create(
            user=user, county=d["county"], sub_county=d["sub_county"], farm_name=d["farm_name"])
        FarmerActivity.objects.bulk_create(
            [FarmerActivity(farmer=profile, activity=a) for a in d["activities"]])


class BuyerRegistrationForm(BaseRegistrationForm):
    role = CustomUser.Role.BUYER
    county = forms.ChoiceField(choices=COUNTY_CHOICES)
    delivery_address = forms.CharField(max_length=200, required=False)

    def create_profiles(self, user):
        BuyerProfile.objects.create(
            user=user, county=self.cleaned_data["county"], delivery_address=self.cleaned_data["delivery_address"])