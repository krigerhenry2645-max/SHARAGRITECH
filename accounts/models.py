from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ObjectDoesNotExist
from django.db import models

from core.constants import COUNTY_CHOICES


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "System Administrator"
        FARMER = "FARMER", "Farmer"
        BUYER = "BUYER", "Buyer"
        PROVIDER = "PROVIDER", "Agricultural Service Provider"
        COOP_ADMIN = "COOP_ADMIN", "Cooperative Administrator"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.BUYER)
    phone_number = models.CharField(max_length=15, blank=True)

    class Meta:
        indexes = [models.Index(fields=["role"])]

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.username

    def has_activity(self, code):
        """True if this user is a farmer who has activated the module, e.g. 'POULTRY'."""
        try:
            return self.role == self.Role.FARMER and self.farmer_profile.activities.filter(code=code).exists()
        except ObjectDoesNotExist:
            return False

    def farmer_modules(self):
        """The farming activities this farmer has selected (used to build the menu)."""
        try:
            return list(self.farmer_profile.activities.order_by("id"))
        except ObjectDoesNotExist:
            return []


class FarmingActivity(models.Model):
    """The five enterprises. These rows are created automatically (see apps.py)."""
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=60)
    icon = models.CharField(max_length=40, default="bi-flower1")
    url_name = models.CharField(max_length=40)

    class Meta:
        verbose_name_plural = "farming activities"
        ordering = ["id"]

    def __str__(self):
        return self.name


class FarmerProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="farmer_profile")
    county = models.CharField(max_length=50, choices=COUNTY_CHOICES)
    sub_county = models.CharField(max_length=80)
    farm_name = models.CharField(max_length=120)
    activities = models.ManyToManyField(FarmingActivity, through="FarmerActivity", related_name="farmers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["county"])]

    def __str__(self):
        return f"{self.user} ({self.farm_name})"


class FarmerActivity(models.Model):
    """Which farmer runs which enterprise. A farmer can have many; each pair appears once."""
    farmer = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE)
    activity = models.ForeignKey(FarmingActivity, on_delete=models.CASCADE)
    added_on = models.DateField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["farmer", "activity"], name="uniq_farmer_activity")]

    def __str__(self):
        return f"{self.farmer} - {self.activity}"


class BuyerProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="buyer_profile")
    county = models.CharField(max_length=50, choices=COUNTY_CHOICES)
    delivery_address = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"Buyer {self.user}"