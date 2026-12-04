from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.shortcuts import redirect, render

from . import forms

# kind in the URL -> (form class, label shown on the page, short description)
REGISTRATION = {
    "farmer": (forms.FarmerRegistrationForm, "Farmer",
               "Manage your farm enterprises, sell produce and track your money."),
    "buyer": (forms.BuyerRegistrationForm, "Buyer",
              "Browse the marketplace and buy produce and farm inputs."),
}


class SiteLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = forms.LoginForm
    redirect_authenticated_user = True


def register_choose(request):
    options = [(key, value[1], value[2]) for key, value in REGISTRATION.items()]
    return render(request, "accounts/register_choose.html", {"options": options})


def register(request, kind):
    if kind not in REGISTRATION:
        return redirect("accounts:register_choose")
    form_class, label, _ = REGISTRATION[kind]
    form = form_class(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():  # user + profile + activities are saved together or not at all
            user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
       # messages.success(request, f"Welcome to SHARAGRITECH, {user.first_name or user.username}!")
        return redirect("core:dashboard")
    return render(request, "accounts/register.html", {"form": form, "label": label})