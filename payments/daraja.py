"""Thin Safaricom Daraja client. Credentials come ONLY from settings (which read .env)."""
import base64

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

BASES = {"sandbox": "https://sandbox.safaricom.co.ke", "production": "https://api.safaricom.co.ke"}
TIMEOUT = 20  # seconds: never wait forever for Safaricom


class DarajaError(Exception):
    """Something went wrong talking to M-Pesa. The message is safe to show to the user."""


def _base():
    return BASES.get(settings.MPESA_ENV, BASES["sandbox"])


def get_token():
    """OAuth access token, cached for ~50 minutes (Safaricom tokens last an hour)."""
    token = cache.get("daraja_token")
    if token:
        return token
    if not (settings.MPESA_CONSUMER_KEY and settings.MPESA_CONSUMER_SECRET):
        raise DarajaError("M-Pesa credentials are not configured.")
    try:
        r = requests.get(f"{_base()}/oauth/v1/generate?grant_type=client_credentials", timeout=TIMEOUT,
                         auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET))
        r.raise_for_status()
        token = r.json()["access_token"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise DarajaError(f"Could not authenticate with M-Pesa: {exc}")
    cache.set("daraja_token", token, 3000)
    return token


def _post(path, payload):
    try:
        r = requests.post(f"{_base()}{path}", json=payload, timeout=TIMEOUT,
                          headers={"Authorization": f"Bearer {get_token()}"})
        data = r.json()
    except requests.RequestException as exc:
        raise DarajaError(f"Network problem talking to M-Pesa: {exc}")
    except ValueError:
        raise DarajaError("M-Pesa returned an unreadable response.")
    if r.status_code >= 400 and "ResponseCode" not in data:
        raise DarajaError(data.get("errorMessage") or f"M-Pesa error {r.status_code}")
    return data


def _stk_password():
    timestamp = timezone.localtime().strftime("%Y%m%d%H%M%S")
    raw = f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
    return base64.b64encode(raw.encode()).decode(), timestamp


def stk_push(phone, amount, reference, description, callback_url):
    """Ask Safaricom to pop up the M-Pesa PIN prompt on the customer's phone."""
    password, timestamp = _stk_password()
    return _post("/mpesa/stkpush/v1/processrequest", {
        "BusinessShortCode": settings.MPESA_SHORTCODE, "Password": password, "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline", "Amount": int(amount), "PartyA": phone,
        "PartyB": settings.MPESA_SHORTCODE, "PhoneNumber": phone, "CallBackURL": callback_url,
        "AccountReference": reference[:12], "TransactionDesc": description[:13]})


def stk_query(checkout_request_id):
    """Ask Safaricom what happened to a push whose callback never arrived."""
    password, timestamp = _stk_password()
    return _post("/mpesa/stkpushquery/v1/query", {
        "BusinessShortCode": settings.MPESA_SHORTCODE, "Password": password, "Timestamp": timestamp,
        "CheckoutRequestID": checkout_request_id})


def register_c2b(validation_url, confirmation_url):
    return _post("/mpesa/c2b/v1/registerurl", {
        "ShortCode": settings.MPESA_SHORTCODE, "ResponseType": "Completed",
        "ConfirmationURL": confirmation_url, "ValidationURL": validation_url})


def b2c(phone, amount, remarks, occasion, result_url, timeout_url, originator_id):
    """Send money from the business to a customer's M-Pesa (a payout)."""
    return _post("/mpesa/b2c/v1/paymentrequest", {
        "OriginatorConversationID": originator_id, "InitiatorName": settings.MPESA_INITIATOR_NAME,
        "SecurityCredential": settings.MPESA_SECURITY_CREDENTIAL, "CommandID": "BusinessPayment",
        "Amount": int(amount), "PartyA": settings.MPESA_B2C_SHORTCODE, "PartyB": phone,
        "Remarks": remarks[:100], "QueueTimeOutURL": timeout_url, "ResultURL": result_url, "Occasion": occasion[:100]})