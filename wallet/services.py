"""All money movement goes through post(). Nothing else may write ledger rows.

Rules enforced here:
  * Decimal only, never float.
  * Every transaction balances: total debits equal total credits.
  * `reference` is unique, so posting the same reference twice is a harmless no-op.
  * Everything runs in one atomic block, and no wallet account can go negative.
"""
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Sum

from .models import Wallet, WalletEntry, WalletTransaction, WithdrawalRequest

A = WalletEntry.Account
ZERO = Decimal("0.00")
LIABILITY = (A.AVAILABLE, A.PENDING, A.HOLD, A.DEPOSIT)  # accounts that must never go negative


class LedgerError(Exception):
    pass


class InsufficientFunds(LedgerError):
    pass


def account_balance(wallet, account):
    """Balance of one account: credits minus debits."""
    entries = WalletEntry.objects.filter(wallet=wallet, account=account)
    credits = entries.filter(direction="CR").aggregate(t=Sum("amount"))["t"] or ZERO
    debits = entries.filter(direction="DR").aggregate(t=Sum("amount"))["t"] or ZERO
    return credits - debits


def balances(wallet):
    return {
        "available": account_balance(wallet, A.AVAILABLE),
        "pending": account_balance(wallet, A.PENDING),
        "deposit": account_balance(wallet, A.DEPOSIT),
        "hold": account_balance(wallet, A.HOLD),
    }


@transaction.atomic
def post(reference, kind, description, lines, created_by=None, reversal_of=None):
    """Record a transaction. lines = [(wallet_or_None, account, 'DR' or 'CR', amount), ...]"""
    existing = WalletTransaction.objects.filter(reference=reference).first()
    if existing:
        return existing  # already posted: do nothing (this is what stops duplicates)

    lines = [(w, acc, d, Decimal(amt).quantize(Decimal("0.01"))) for w, acc, d, amt in lines]
    debit = sum((a for _, _, d, a in lines if d == "DR"), ZERO)
    credit = sum((a for _, _, d, a in lines if d == "CR"), ZERO)
    if debit != credit or debit <= 0:
        raise LedgerError(f"Unbalanced transaction {reference}: DR {debit} / CR {credit}")

    wallet_ids = sorted({w.pk for w, *_ in lines if w is not None})
    list(Wallet.objects.select_for_update().filter(pk__in=wallet_ids))  # lock the wallets on real databases

    txn = WalletTransaction.objects.create(reference=reference, kind=kind, description=description,
                                           amount=debit, created_by=created_by, reversal_of=reversal_of)
    WalletEntry.objects.bulk_create([
        WalletEntry(transaction=txn, wallet=w, account=acc, direction=d, amount=a) for w, acc, d, a in lines])

    for wallet in {w for w, *_ in lines if w is not None}:
        for account in LIABILITY:
            if account_balance(wallet, account) < 0:
                raise InsufficientFunds(f"Insufficient {account.lower()} funds.")  # undoes the whole transaction
    return txn


def reverse_transaction(txn, by, reason=""):
    """Fix a mistake by posting the mirror image as a NEW transaction. The original is never touched."""
    if txn.kind == WalletTransaction.Kind.REVERSAL or hasattr(txn, "reversed_by"):
        raise LedgerError("This transaction is already reversed (or is itself a reversal).")
    lines = [(e.wallet, e.account, "CR" if e.direction == "DR" else "DR", e.amount) for e in txn.entries.all()]
    return post(f"REV-{txn.reference}", WalletTransaction.Kind.REVERSAL,
                f"Reversal of {txn.reference}. {reason}".strip(), lines, created_by=by, reversal_of=txn)


# ---- one helper per business event -------------------------------------------------

def post_deposit(wallet, amount, receipt, note="Deposit"):
    return post(f"DEP-{receipt}", WalletTransaction.Kind.DEPOSIT, note,
                [(None, A.MPESA, "DR", amount), (wallet, A.DEPOSIT, "CR", amount)])


def request_withdrawal(wallet, amount, phone):
    """Moves the money from AVAILABLE into HOLD and records the request."""
    amount = Decimal(amount)
    if amount < settings.MIN_WITHDRAWAL:
        raise LedgerError(f"Minimum withdrawal is KES {settings.MIN_WITHDRAWAL}.")
    with transaction.atomic():
        withdrawal = WithdrawalRequest.objects.create(wallet=wallet, amount=amount, phone=phone)
        post(f"WDHOLD-{withdrawal.pk}", WalletTransaction.Kind.WITHDRAWAL_HOLD, f"Withdrawal #{withdrawal.pk} requested",
             [(wallet, A.AVAILABLE, "DR", amount), (wallet, A.HOLD, "CR", amount)])
    return withdrawal


def release_withdrawal_hold(withdrawal, status, note=""):
    """Rejected or failed: return the held money to AVAILABLE."""
    with transaction.atomic():
        withdrawal = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal.pk)
        if withdrawal.status in (WithdrawalRequest.Status.PAID, WithdrawalRequest.Status.REJECTED,
                                 WithdrawalRequest.Status.FAILED):
            return withdrawal
        post(f"WDREL-{withdrawal.pk}", WalletTransaction.Kind.WITHDRAWAL_RELEASE,
             f"Withdrawal #{withdrawal.pk} returned. {note}",
             [(withdrawal.wallet, A.HOLD, "DR", withdrawal.amount), (withdrawal.wallet, A.AVAILABLE, "CR", withdrawal.amount)])
        withdrawal.status, withdrawal.note = status, note[:200]
        withdrawal.save()
    return withdrawal


def complete_withdrawal(withdrawal, receipt=""):
    """Payout succeeded (used from Step 12)."""
    with transaction.atomic():
        withdrawal = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal.pk)
        if withdrawal.status == WithdrawalRequest.Status.PAID:
            return withdrawal
        post(f"WDPAID-{withdrawal.pk}", WalletTransaction.Kind.WITHDRAWAL_PAID,
             f"Withdrawal #{withdrawal.pk} paid ({receipt})",
             [(withdrawal.wallet, A.HOLD, "DR", withdrawal.amount), (None, A.MPESA, "CR", withdrawal.amount)])
        withdrawal.status = WithdrawalRequest.Status.PAID
        withdrawal.note = receipt
        withdrawal.save()
    return withdrawal