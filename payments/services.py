"""Payment orchestration.

Golden rules:
  1. Record every attempt BEFORE calling Safaricom.
  2. Verify (amount, receipt, not a duplicate) BEFORE giving anyone money or marking an order paid.
  3. Never process the same receipt twice.
"""
import logging
import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from orders import services as order_services
from wallet import services as ledger
from wallet.models import Wallet, WithdrawalRequest

from . import daraja
from .daraja import DarajaError
from .models import MpesaCallback, MpesaPayment, MpesaPayout, MpesaTransaction

log = logging.getLogger(__name__)
P = MpesaPayment.Status


def callback_url(name, **kwargs):
    """Public URL Safaricom will call. The shared secret in the path stops strangers faking callbacks."""
    kwargs["secret"] = settings.MPESA_CALLBACK_SECRET
    return settings.MPESA_CALLBACK_BASE_URL + reverse(f"payments:{name}", kwargs=kwargs)


# ------------------------------------------------------------------ STK push

def initiate_stk(user, amount, phone, purpose, order=None):
    amount = Decimal(amount)
    if amount != amount.to_integral_value() or amount < 1:
        raise DarajaError("M-Pesa amounts must be whole shillings.")

    payment = MpesaPayment.objects.create(  # rule 1: record first
        user=user, purpose=purpose, order=order, amount=amount, phone=phone, simulated=settings.MPESA_SIMULATE)

    if settings.MPESA_SIMULATE:
        payment.checkout_request_id = f"SIM-{uuid.uuid4().hex[:20]}"
        payment.status = P.PENDING
        payment.save()
        return payment

    reference = f"ORD{order.pk}" if order else f"DEP{user.pk}"
    try:
        data = daraja.stk_push(phone, amount, reference, "SHARAGRITECH", callback_url("stk_callback"))
    except DarajaError as exc:
        payment.status, payment.result_desc = P.FAILED, str(exc)[:300]
        payment.save()
        raise

    if str(data.get("ResponseCode")) == "0":
        payment.merchant_request_id = data.get("MerchantRequestID", "")
        payment.checkout_request_id = data.get("CheckoutRequestID")
        payment.status = P.PENDING
    else:
        payment.status = P.FAILED
        payment.result_desc = (data.get("ResponseDescription") or data.get("errorMessage") or "Request rejected")[:300]
    payment.save()
    if payment.status == P.FAILED:
        raise DarajaError(payment.result_desc)
    return payment


def _fulfil(payment, receipt):
    """Apply a verified payment. Returns True if the business effect was applied."""
    if payment.purpose == MpesaPayment.Purpose.ORDER:
        return order_services.settle_order(payment.order, f"ORDERPAY-{receipt}",
                                           f"Order #{payment.order_id} paid by M-Pesa {receipt}")
    ledger.post_deposit(payment.user.wallet, payment.amount, receipt, "M-Pesa deposit")
    return True


def process_stk_callback(payload):
    """Handles Safaricom's STK result. Safe against retries, tampering and duplicates."""
    try:
        body = payload["Body"]["stkCallback"]
        checkout_id = body["CheckoutRequestID"]
        code = int(body["ResultCode"])
    except (KeyError, TypeError, ValueError):
        MpesaCallback.objects.create(kind="STK", payload=payload if isinstance(payload, dict) else {}, note="malformed")
        return "malformed"

    cb = MpesaCallback.objects.create(kind="STK", key=checkout_id, payload=payload)  # audit copy of everything we receive

    with transaction.atomic():
        payment = MpesaPayment.objects.select_for_update().filter(checkout_request_id=checkout_id).first()
        if payment is None:
            cb.note = "unmatched"; cb.save()
            return "unmatched"
        if payment.status in MpesaPayment.FINAL:  # Safaricom retries: ignore repeats
            cb.note = "duplicate"; cb.save()
            return "duplicate"

        payment.result_code, payment.result_desc = str(code), str(body.get("ResultDesc", ""))[:300]
        if code != 0:  # customer cancelled (1032), wrong PIN, no funds ...
            payment.status = P.CANCELLED if code == 1032 else P.FAILED
            payment.save()
            cb.note = "failed"; cb.save()
            return "failed"

        try:
            items = {i["Name"]: i.get("Value") for i in body["CallbackMetadata"]["Item"]}
            amount, receipt = Decimal(str(items["Amount"])), str(items["MpesaReceiptNumber"])
        except (KeyError, TypeError, ValueError, ArithmeticError):
            payment.status, payment.result_desc = P.REVIEW, "Success callback missing amount or receipt"
            payment.save(); cb.note = "review: malformed metadata"; cb.save()
            return "review"

        if amount != payment.amount:  # rule 2: the amount paid must match what we asked for
            payment.status, payment.result_desc = P.REVIEW, f"Amount mismatch: paid {amount}, expected {payment.amount}"
            payment.save(); cb.note = "review: amount mismatch"; cb.save()
            return "review"

        try:
            with transaction.atomic():
                MpesaTransaction.objects.create(payment=payment, receipt_number=receipt, amount=amount,
                                                phone=str(items.get("PhoneNumber", "")))
        except IntegrityError:  # rule 3: this receipt was already used
            payment.status, payment.result_desc = P.REVIEW, f"Receipt {receipt} already used"
            payment.save(); cb.note = "review: duplicate receipt"; cb.save()
            return "duplicate"

        if _fulfil(payment, receipt):
            payment.status = P.SUCCESS
            cb.note = "success"
        else:  # e.g. the order was cancelled while the customer was paying
            payment.status, payment.result_desc = P.REVIEW, "Paid but the order is no longer payable - refund needed"
            cb.note = "review: order not payable"
        payment.save(); cb.save()
        return payment.status.lower()


def reconcile_payment(payment):
    """Use STK Query on a payment whose callback never came. The query never returns the receipt,
    so a 'paid' answer is flagged for manual review rather than credited automatically."""
    if payment.simulated or payment.status != P.PENDING or not payment.checkout_request_id:
        return payment
    try:
        data = daraja.stk_query(payment.checkout_request_id)
    except DarajaError as exc:
        log.warning("STK query failed: %s", exc)
        return payment
    code = data.get("ResultCode")
    if code is None:
        return payment
    with transaction.atomic():
        payment = MpesaPayment.objects.select_for_update().get(pk=payment.pk)
        if payment.status != P.PENDING:
            return payment
        payment.result_code, payment.result_desc = str(code), str(data.get("ResultDesc", ""))[:300]
        if str(code) == "0":
            payment.status = P.REVIEW
            payment.result_desc = "Safaricom says paid but no callback arrived; verify the receipt manually"
        else:
            payment.status = P.CANCELLED if str(code) == "1032" else P.FAILED
        payment.save()
    return payment


def reconcile_pending(older_than_minutes=2):
    cutoff = timezone.now() - timedelta(minutes=older_than_minutes)
    count = 0
    for payment in MpesaPayment.objects.filter(status=P.PENDING, created_at__lt=cutoff, simulated=False):
        reconcile_payment(payment)
        count += 1
    return count


def simulate_stk_result(payment, outcome):
    """DEBUG only: builds the same message Safaricom would send and runs it through the REAL handler."""
    if not settings.MPESA_SIMULATE:
        raise DarajaError("Simulation is disabled.")
    if outcome == "success":
        receipt = "SIM" + uuid.uuid4().hex[:7].upper()
        body = {"MerchantRequestID": "sim", "CheckoutRequestID": payment.checkout_request_id, "ResultCode": 0,
                "ResultDesc": "The service request is processed successfully.",
                "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": float(payment.amount)},
                                              {"Name": "MpesaReceiptNumber", "Value": receipt},
                                              {"Name": "PhoneNumber", "Value": int(payment.phone)}]}}
    else:
        code = 1032 if outcome == "cancel" else 1
        body = {"MerchantRequestID": "sim", "CheckoutRequestID": payment.checkout_request_id, "ResultCode": code,
                "ResultDesc": "Request cancelled by user" if code == 1032 else "Insufficient funds"}
    return process_stk_callback({"Body": {"stkCallback": body}})


# ------------------------------------------------------------------ C2B (customer pays your paybill directly)

def _wallet_from_ref(ref):
    if ref.startswith("SAG") and ref[3:].isdigit():
        return Wallet.objects.filter(pk=int(ref[3:])).select_related("user").first()
    return None


def process_c2b_validation(payload):
    """Safaricom asks: should we accept this payment? Yes only if the account reference is a real wallet."""
    MpesaCallback.objects.create(kind="C2B_VALIDATION", key=str(payload.get("TransID", "")), payload=payload)
    if _wallet_from_ref(str(payload.get("BillRefNumber", "")).strip().upper()):
        return {"ResultCode": "0", "ResultDesc": "Accepted"}
    return {"ResultCode": "C2B00012", "ResultDesc": "Invalid account number"}


def process_c2b_confirmation(payload):
    cb = MpesaCallback.objects.create(kind="C2B_CONFIRMATION", key=str(payload.get("TransID", "")), payload=payload)
    receipt = str(payload.get("TransID", ""))
    wallet = _wallet_from_ref(str(payload.get("BillRefNumber", "")).strip().upper())
    try:
        amount = Decimal(str(payload.get("TransAmount")))
    except ArithmeticError:
        cb.note = "bad amount"; cb.save()
        return
    if not wallet or not receipt or amount <= 0:
        cb.note = "unmatched account"; cb.save()
        return
    try:
        with transaction.atomic():
            MpesaTransaction.objects.create(channel="C2B", receipt_number=receipt, amount=amount,
                                            phone=str(payload.get("MSISDN", ""))[:15], account_reference=wallet.account_number)
            ledger.post_deposit(wallet, amount, receipt, "M-Pesa pay-bill deposit")
    except IntegrityError:  # same notification delivered twice
        cb.note = "duplicate"; cb.save()
        return
    cb.note = "success"; cb.save()


# ------------------------------------------------------------------ B2C payouts

def initiate_b2c(withdrawal, admin_user):
    """Admin-authorised payout. The money was already moved to HOLD when the farmer asked to withdraw."""
    with transaction.atomic():
        withdrawal = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal.pk)
        if withdrawal.status != WithdrawalRequest.Status.REQUESTED:
            raise ledger.LedgerError("Withdrawal is not awaiting approval.")
        if ledger.account_balance(withdrawal.wallet, ledger.A.HOLD) < withdrawal.amount:
            raise ledger.LedgerError("Held funds are insufficient for this payout.")
        originator_id = f"WD{withdrawal.pk}-{uuid.uuid4().hex[:10]}"
        payout = MpesaPayout.objects.create(
            withdrawal=withdrawal, amount=withdrawal.amount, phone=withdrawal.phone, approved_by=admin_user,
            originator_conversation_id=originator_id, simulated=settings.MPESA_SIMULATE)
        withdrawal.status = WithdrawalRequest.Status.PROCESSING
        withdrawal.reviewed_by, withdrawal.reviewed_at = admin_user, timezone.now()
        withdrawal.save()

    if settings.MPESA_SIMULATE:
        payout.status = MpesaPayout.Status.PROCESSING
        payout.save()
        return payout

    try:
        data = daraja.b2c(withdrawal.phone, withdrawal.amount, f"SHARAGRITECH payout #{withdrawal.pk}", "Farm earnings",
                          callback_url("b2c_result"), callback_url("b2c_timeout"), originator_id)
    except DarajaError as exc:
        payout.status, payout.result_desc = MpesaPayout.Status.FAILED, str(exc)[:300]
        payout.save()
        ledger.release_withdrawal_hold(withdrawal, WithdrawalRequest.Status.FAILED, str(exc))
        raise

    if str(data.get("ResponseCode")) == "0":
        payout.status = MpesaPayout.Status.PROCESSING
        payout.conversation_id = data.get("ConversationID", "")
        payout.save()
    else:
        desc = data.get("ResponseDescription") or "Rejected"
        payout.status, payout.result_desc = MpesaPayout.Status.FAILED, desc[:300]
        payout.save()
        ledger.release_withdrawal_hold(withdrawal, WithdrawalRequest.Status.FAILED, desc)
        raise DarajaError(desc)
    return payout


def process_b2c_result(payload):
    try:
        result = payload["Result"]
        originator_id, code = result["OriginatorConversationID"], int(result["ResultCode"])
    except (KeyError, TypeError, ValueError):
        MpesaCallback.objects.create(kind="B2C_RESULT", payload=payload if isinstance(payload, dict) else {}, note="malformed")
        return "malformed"

    cb = MpesaCallback.objects.create(kind="B2C_RESULT", key=originator_id, payload=payload)
    with transaction.atomic():
        payout = MpesaPayout.objects.select_for_update().filter(originator_conversation_id=originator_id).first()
        if payout is None:
            cb.note = "unmatched"; cb.save()
            return "unmatched"
        if payout.status in (MpesaPayout.Status.SUCCESS, MpesaPayout.Status.FAILED):
            cb.note = "duplicate"; cb.save()
            return "duplicate"

        payout.result_desc = str(result.get("ResultDesc", ""))[:300]
        if code == 0:
            params = {p["Key"]: p.get("Value") for p in result.get("ResultParameters", {}).get("ResultParameter", [])}
            payout.receipt_number = str(params.get("TransactionReceipt", ""))
            payout.status = MpesaPayout.Status.SUCCESS
            payout.save()
            ledger.complete_withdrawal(payout.withdrawal, payout.receipt_number)
            cb.note = "success"
        else:
            payout.status = MpesaPayout.Status.FAILED
            payout.save()
            ledger.release_withdrawal_hold(payout.withdrawal, WithdrawalRequest.Status.FAILED, payout.result_desc)
            cb.note = "failed"
        cb.save()
    return cb.note


def process_b2c_timeout(payload):
    originator_id = (payload.get("Result") or {}).get("OriginatorConversationID", "") if isinstance(payload, dict) else ""
    MpesaCallback.objects.create(kind="B2C_TIMEOUT", key=originator_id,
                                 payload=payload if isinstance(payload, dict) else {}, note="timeout")
    MpesaPayout.objects.filter(originator_conversation_id=originator_id,
                               status=MpesaPayout.Status.PROCESSING).update(status=MpesaPayout.Status.TIMEOUT)


def simulate_b2c_result(payout, outcome):
    if not settings.MPESA_SIMULATE:
        raise DarajaError("Simulation is disabled.")
    result = {"OriginatorConversationID": payout.originator_conversation_id, "ConversationID": "sim",
              "ResultCode": 0 if outcome == "success" else 2001,
              "ResultDesc": "The service request is processed successfully." if outcome == "success"
              else "The initiator information is invalid."}
    if outcome == "success":
        result["ResultParameters"] = {"ResultParameter": [
            {"Key": "TransactionReceipt", "Value": "SIMB" + uuid.uuid4().hex[:6].upper()}]}
    return process_b2c_result({"Result": result})