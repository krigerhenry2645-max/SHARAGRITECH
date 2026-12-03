import hmac
import json
import logging

from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.permissions import role_required
from orders.models import Order
from wallet.services import balances

from . import services
from .daraja import DarajaError
from .models import MpesaPayment, MpesaPayout

log = logging.getLogger(__name__)
ACK = {"ResultCode": 0, "ResultDesc": "Accepted"}  # what Safaricom expects back
ROLES = ("FARMER", "BUYER", "PROVIDER", "COOP_ADMIN")


# ------------------------------------------------------------ pages for customers

@role_required(*ROLES)
def order_pay(request, pk):
    order = get_object_or_404(Order, pk=pk, buyer=request.user)
    if order.status != Order.Status.PENDING_PAYMENT:
        return redirect("orders:order_detail", pk=order.pk)
    if request.method == "POST":
        try:
            payment = services.initiate_stk(request.user, order.total, order.phone, "ORDER", order=order)
            return redirect("payments:status", pk=payment.pk)
        except DarajaError as exc:
            messages.error(request, f"Could not start M-Pesa payment: {exc}")
    return render(request, "payments/order_pay.html", {
        "order": order, "deposit": balances(request.user.wallet)["deposit"]})


def _own_payment(request, pk):
    queryset = MpesaPayment.objects.all() if request.user.role == "ADMIN" else MpesaPayment.objects.filter(user=request.user)
    return get_object_or_404(queryset, pk=pk)  # someone else's payment is a 404


@role_required(*ROLES, "ADMIN")
def status_page(request, pk):
    return render(request, "payments/status.html", {"payment": _own_payment(request, pk), "simulate": settings.MPESA_SIMULATE})


@role_required(*ROLES, "ADMIN")
def status_json(request, pk):
    """The status page asks this every 3 seconds."""
    payment = _own_payment(request, pk)
    if payment.status == "PENDING" and not payment.simulated:
        if cache.add(f"stkq:{payment.pk}", 1, 20):  # ask Safaricom at most every 20 seconds
            if (timezone.now() - payment.created_at).total_seconds() > 45:
                payment = services.reconcile_payment(payment)
    next_url = ""
    if payment.status == "SUCCESS":
        next_url = reverse("orders:order_detail", args=[payment.order_id]) if payment.order_id else reverse("wallet:dashboard")
    elif payment.status in ("FAILED", "CANCELLED"):
        next_url = reverse("payments:order_pay", args=[payment.order_id]) if payment.order_id else reverse("wallet:deposit")
    return JsonResponse({"status": payment.status, "label": payment.get_status_display(),
                         "desc": payment.result_desc, "next": next_url})


@role_required(*ROLES, "ADMIN")
@require_POST
def simulate_stk(request, pk, outcome):
    payment = _own_payment(request, pk)
    if not settings.MPESA_SIMULATE or not payment.simulated or outcome not in ("success", "fail", "cancel"):
        raise PermissionDenied
    services.simulate_stk_result(payment, outcome)
    return redirect("payments:status", pk=payment.pk)


# ------------------------------------------------------------ callbacks FROM Safaricom

def _check_secret(secret):
    if not hmac.compare_digest(str(secret), str(settings.MPESA_CALLBACK_SECRET)):
        raise Http404


def _callback_view(handler):
    """Wraps a handler as a callback endpoint: POST only, secret in the URL, always answers Safaricom."""
    @csrf_exempt  # Safaricom is not a browser, so it cannot send a CSRF token; the URL secret protects instead
    @require_POST
    def view(request, secret):
        _check_secret(secret)
        try:
            payload = json.loads(request.body.decode() or "{}")
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({"ResultCode": 1, "ResultDesc": "Bad JSON"}, status=400)
        try:
            out = handler(payload)
        except Exception:  # never let an error make Safaricom retry forever
            log.exception("Callback handler failed")
            out = None
        return JsonResponse(out if isinstance(out, dict) else ACK)
    return view


stk_callback = _callback_view(services.process_stk_callback)
c2b_validation = _callback_view(services.process_c2b_validation)
c2b_confirmation = _callback_view(lambda payload: (services.process_c2b_confirmation(payload), ACK)[1])
b2c_result = _callback_view(services.process_b2c_result)
b2c_timeout = _callback_view(services.process_b2c_timeout)


# ------------------------------------------------------------ administrator

@role_required("ADMIN")
def monitor(request):
    return render(request, "payments/monitor.html", {
        "payments": MpesaPayment.objects.select_related("user", "order")[:100],
        "payouts": MpesaPayout.objects.select_related("withdrawal__wallet__user")[:50],
        "simulate": settings.MPESA_SIMULATE})


@role_required("ADMIN")
@require_POST
def reconcile(request):
    count = services.reconcile_pending(older_than_minutes=0)
    messages.info(request, f"Asked Safaricom about {count} pending payment(s).")
    return redirect("payments:monitor")


@role_required("ADMIN")
@require_POST
def simulate_payout(request, pk, outcome):
    payout = get_object_or_404(MpesaPayout, pk=pk)
    if not settings.MPESA_SIMULATE or not payout.simulated or outcome not in ("success", "fail"):
        raise PermissionDenied
    services.simulate_b2c_result(payout, outcome)
    return redirect("payments:monitor")