import uuid

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.permissions import role_required

from . import services as ledger
from .forms import DateRangeForm, WithdrawForm
from .models import FarmExpense, FarmIncome, WalletEntry, WalletTransaction, WithdrawalRequest

WALLET_ROLES = ("FARMER", "BUYER", "PROVIDER", "COOP_ADMIN")


@role_required(*WALLET_ROLES)
def dashboard(request):
    wallet = request.user.wallet
    form = DateRangeForm(request.GET or None)
    start = end = None
    if form.is_valid():
        start, end = form.cleaned_data["start"], form.cleaned_data["end"]

    entries = WalletEntry.objects.filter(wallet=wallet).select_related("transaction").order_by("-transaction__created_at", "-id")
    incomes, expenses = FarmIncome.objects.none(), FarmExpense.objects.none()
    if request.user.role == "FARMER":
        incomes = FarmIncome.objects.filter(farmer__user=request.user)
        expenses = FarmExpense.objects.filter(farmer__user=request.user)
    if start:
        entries = entries.filter(transaction__created_at__date__gte=start)
        incomes, expenses = incomes.filter(date__gte=start), expenses.filter(date__gte=start)
    if end:
        entries = entries.filter(transaction__created_at__date__lte=end)
        incomes, expenses = incomes.filter(date__lte=end), expenses.filter(date__lte=end)

    total_income = incomes.aggregate(t=Sum("amount"))["t"] or 0
    total_expense = expenses.aggregate(t=Sum("amount"))["t"] or 0
    return render(request, "wallet/dashboard.html", {
        "bal": ledger.balances(wallet), "entries": entries[:100], "form": form, "account": wallet.account_number,
        "total_income": total_income, "total_expense": total_expense, "net": total_income - total_expense,
        "withdrawals": wallet.withdrawals.all()[:10], "dev_tools": settings.DEBUG})


@role_required(*WALLET_ROLES)
@require_POST
def dev_test_credit(request):
    """TEMPORARY: adds KES 1,000 of TEST credit so you can try wallet payments. Deleted in Step 12."""
    if not settings.DEBUG:
        raise PermissionDenied
    wallet = request.user.wallet
    ledger.post(f"DEVCREDIT-{uuid.uuid4().hex[:10]}", "DEPOSIT", "TEST ONLY credit (not real money)",
                [(None, ledger.A.MPESA, "DR", 1000), (wallet, ledger.A.DEPOSIT, "CR", 1000)])
    messages.warning(request, "TEST ONLY: KES 1,000 test credit added.")
    return redirect("wallet:dashboard")


@role_required("FARMER")
def withdraw(request):
    form = WithdrawForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            withdrawal = ledger.request_withdrawal(request.user.wallet, form.cleaned_data["amount"], form.cleaned_data["phone"])
        except ledger.LedgerError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Withdrawal #{withdrawal.pk} requested. An administrator must approve it before payout.")
            return redirect("wallet:dashboard")
    return render(request, "wallet/money_form.html", {
        "form": form, "title": "Withdraw earnings to M-Pesa", "button": "Request withdrawal",
        "note": "Only released (available) earnings can be withdrawn. Pending earnings and deposited credit cannot."})


# ---------------- administrator ----------------

@role_required("ADMIN")
def admin_withdrawals(request):
    return render(request, "wallet/admin_withdrawals.html", {
        "withdrawals": WithdrawalRequest.objects.select_related("wallet__user")[:100]})


@role_required("ADMIN")
@require_POST
def withdrawal_reject(request, pk):
    withdrawal = get_object_or_404(WithdrawalRequest, pk=pk)
    if withdrawal.status != WithdrawalRequest.Status.REQUESTED:
        messages.warning(request, "This withdrawal has already been handled.")
    else:
        ledger.release_withdrawal_hold(withdrawal, WithdrawalRequest.Status.REJECTED, "Rejected by administrator")
        messages.info(request, "Withdrawal rejected and the money returned to the farmer.")
    return redirect("wallet:admin_withdrawals")


@role_required("ADMIN")
def admin_transactions(request):
    return render(request, "wallet/admin_transactions.html", {
        "txns": WalletTransaction.objects.prefetch_related("entries__wallet")[:100]})


@role_required("ADMIN")
@require_POST
def reverse(request, pk):
    txn = get_object_or_404(WalletTransaction, pk=pk)
    try:
        ledger.reverse_transaction(txn, request.user, request.POST.get("reason", ""))
        messages.success(request, f"{txn.reference} reversed.")
    except ledger.LedgerError as exc:
        messages.error(request, str(exc))
    return redirect("wallet:admin_transactions")