from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from wallet.services import balances


def home(request):
    return render(request, "core/home.html")


@login_required
def dashboard(request):
    user = request.user
    return render(request, "core/dashboard.html", {
        "modules": user.farmer_modules(),
        "wallet": balances(user.wallet) if user.role != "ADMIN" else None,
    })