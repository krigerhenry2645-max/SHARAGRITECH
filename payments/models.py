from django.conf import settings
from django.db import models


class MpesaPayment(models.Model):
    """Created BEFORE anything is sent to Safaricom, so every attempt is on record."""

    class Purpose(models.TextChoices):
        ORDER = "ORDER", "Order payment"
        DEPOSIT = "DEPOSIT", "Wallet deposit"

    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        PENDING = "PENDING", "Waiting for customer"
        SUCCESS = "SUCCESS", "Successful"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"
        REVIEW = "REVIEW", "Needs manual review"

    FINAL = ("SUCCESS", "FAILED", "CANCELLED", "REVIEW")  # statuses that never change again

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mpesa_payments")
    purpose = models.CharField(max_length=10, choices=Purpose.choices)
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    phone = models.CharField(max_length=12)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.INITIATED)
    merchant_request_id = models.CharField(max_length=60, blank=True)
    checkout_request_id = models.CharField(max_length=80, null=True, blank=True, unique=True)
    result_code = models.CharField(max_length=10, blank=True)
    result_desc = models.CharField(max_length=300, blank=True)
    simulated = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]


class MpesaTransaction(models.Model):
    """A confirmed M-Pesa receipt. The receipt number is UNIQUE, so a receipt can never be applied twice."""

    payment = models.OneToOneField(MpesaPayment, null=True, blank=True, on_delete=models.PROTECT, related_name="transaction")
    channel = models.CharField(max_length=6, choices=[("STK", "STK Push"), ("C2B", "C2B")], default="STK")
    receipt_number = models.CharField(max_length=30, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    phone = models.CharField(max_length=15, blank=True)
    account_reference = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class MpesaCallback(models.Model):
    """A raw copy of every callback Safaricom sends us (the audit trail)."""

    kind = models.CharField(max_length=20)  # STK, C2B_VALIDATION, C2B_CONFIRMATION, B2C_RESULT, B2C_TIMEOUT
    key = models.CharField(max_length=100, blank=True, db_index=True)
    payload = models.JSONField()
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class MpesaPayout(models.Model):
    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        PROCESSING = "PROCESSING", "Processing"
        SUCCESS = "SUCCESS", "Paid"
        FAILED = "FAILED", "Failed"
        TIMEOUT = "TIMEOUT", "Timed out (reconcile)"

    withdrawal = models.OneToOneField("wallet.WithdrawalRequest", on_delete=models.PROTECT, related_name="payout")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    phone = models.CharField(max_length=12)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.INITIATED)
    originator_conversation_id = models.CharField(max_length=80, null=True, blank=True, unique=True)
    conversation_id = models.CharField(max_length=80, blank=True)
    receipt_number = models.CharField(max_length=30, blank=True)
    result_desc = models.CharField(max_length=300, blank=True)
    simulated = models.BooleanField(default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)