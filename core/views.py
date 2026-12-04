
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from wallet.models import Wallet
from wallet.services import balances


def home(request):
    return render(request, "core/home.html")


@login_required
def dashboard(request):
    user = request.user

    # Only load farming modules for farmers.
    modules = (
        user.farmer_modules()
        if user.role == "FARMER"
        else []
    )

    # Safely find the user's wallet.
    wallet = None

    if user.role != "ADMIN":
        wallet_object = Wallet.objects.filter(user=user).first()

        if wallet_object:
            wallet = balances(wallet_object)

    context = {
        "modules": modules,
        "wallet": wallet,
    }

    return render(request, "core/dashboard.html", context)
