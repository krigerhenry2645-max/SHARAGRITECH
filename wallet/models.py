from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Wallet(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def account_number(self):
        """Pay-bill account reference for M-Pesa deposits (used in Step 12)."""
        return f"SAG{self.pk:06d}"

    def __str__(self):
        return f"Wallet of {self.user}"


class ImmutableMixin:
    """Ledger rows can be inserted but never changed or deleted (reverse with a new transaction)."""

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise RuntimeError(f"{self.__class__.__name__} is immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError(f"{self.__class__.__name__} cannot be deleted.")


class WalletTransaction(ImmutableMixin, models.Model):
    class Kind(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Deposit"
        ORDER_PAYMENT = "ORDER_PAYMENT", "Order payment"
        RELEASE = "RELEASE", "Earnings released"
        WITHDRAWAL_HOLD = "WITHDRAWAL_HOLD", "Withdrawal requested"
        WITHDRAWAL_PAID = "WITHDRAWAL_PAID", "Withdrawal paid"
        WITHDRAWAL_RELEASE = "WITHDRAWAL_RELEASE", "Withdrawal returned"
        REVERSAL = "REVERSAL", "Reversal"

    # `unique=True` is the duplicate protection: the same reference can never be posted twice.
    reference = models.CharField(max_length=80, unique=True)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    description = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reversal_of = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversed_by")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["kind"]), models.Index(fields=["created_at"])]

    def __str__(self):
        return f"{self.reference} ({self.amount})"


class WalletEntry(ImmutableMixin, models.Model):
    """One leg of a transaction. For every transaction, total debits equal total credits."""

    class Account(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available (withdrawable earnings)"
        PENDING = "PENDING", "Pending earnings"
        HOLD = "HOLD", "Withdrawal hold"
        DEPOSIT = "DEPOSIT", "Deposited credit"
        MPESA = "MPESA", "M-Pesa clearing (system)"

    transaction = models.ForeignKey(WalletTransaction, on_delete=models.PROTECT, related_name="entries")
    wallet = models.ForeignKey(Wallet, null=True, blank=True, on_delete=models.PROTECT, related_name="entries")
    account = models.CharField(max_length=10, choices=Account.choices)
    direction = models.CharField(max_length=2, choices=[("DR", "Debit"), ("CR", "Credit")])
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])

    class Meta:
        indexes = [models.Index(fields=["wallet", "account"])]


class WithdrawalRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Awaiting approval"
        PROCESSING = "PROCESSING", "Processing"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        REJECTED = "REJECTED", "Rejected"

    wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="withdrawals")
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    phone = models.CharField(max_length=12)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)
    note = models.CharField(max_length=200, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-requested_at"]


class FarmIncome(models.Model):
    OWNER_PATH = "farmer__user"

    class Category(models.TextChoices):
        PRODUCE = "PRODUCE", "Produce sales"
        LIVESTOCK = "LIVESTOCK", "Livestock sales"
        EGGS = "EGGS", "Egg sales"
        FISH = "FISH", "Fish sales"
        HONEY = "HONEY", "Honey sales"
        OTHER = "OTHER", "Other farm income"

    farmer = models.ForeignKey("accounts.FarmerProfile", on_delete=models.CASCADE, related_name="incomes")
    category = models.CharField(max_length=10, choices=Category.choices)
    description = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    date = models.DateField()
    # Filled automatically for marketplace sales; unique so one sale is never recorded twice.
    source_ref = models.CharField(max_length=60, null=True, blank=True, unique=True, editable=False)

    class Meta:
        verbose_name = "income record"
        ordering = ["-date", "-id"]


class FarmExpense(models.Model):
    OWNER_PATH = "farmer__user"

    class Category(models.TextChoices):
        SEEDS = "SEEDS", "Seeds"
        FERTILIZER = "FERTILIZER", "Fertilizers"
        ANIMAL_FEED = "ANIMAL_FEED", "Animal feeds"
        POULTRY_FEED = "POULTRY_FEED", "Poultry feeds"
        FISH_FEED = "FISH_FEED", "Fish feeds"
        VETERINARY = "VETERINARY", "Veterinary services"
        LABOUR = "LABOUR", "Labour"
        TRANSPORT = "TRANSPORT", "Transport"
        EQUIPMENT = "EQUIPMENT", "Equipment"
        OTHER = "OTHER", "Other farming expenses"

    farmer = models.ForeignKey("accounts.FarmerProfile", on_delete=models.CASCADE, related_name="expenses")
    category = models.CharField(max_length=14, choices=Category.choices)
    description = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    date = models.DateField()

    class Meta:
        verbose_name = "expense record"
        ordering = ["-date", "-id"]