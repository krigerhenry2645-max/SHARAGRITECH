from django.db import models

from accounts.models import FarmerProfile
from core.constants import COUNTY_CHOICES


class Farm(models.Model):
    OWNER_PATH = "owner__user"   # how to reach the owning user from a Farm

    owner = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE, related_name="farms")
    name = models.CharField(max_length=120)
    county = models.CharField(max_length=50, choices=COUNTY_CHOICES)
    sub_county = models.CharField(max_length=80, blank=True)
    size_acres = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="uniq_farm_name_per_owner")]

    def __str__(self):
        return self.name