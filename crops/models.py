from django.db import models

from farms.models import Farm

UNITS = [("kg", "Kilogram"), ("g", "Gram"), ("bag", "Bag"), ("tonne", "Tonne"), ("crate", "Crate"), ("bunch", "Bunch")]


class Crop(models.Model):
    OWNER_PATH = "farm__owner__user"

    class Status(models.TextChoices):
        GROWING = "GROWING", "Growing"
        HARVESTED = "HARVESTED", "Harvested"
        FAILED = "FAILED", "Failed"

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="crops")
    name = models.CharField(max_length=100)
    variety = models.CharField(max_length=100, blank=True)
    land_size_acres = models.DecimalField(max_digits=8, decimal_places=2)
    planting_date = models.DateField()
    expected_harvest_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.GROWING)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.name} ({self.variety})" if self.variety else self.name


class CropProduction(models.Model):
    OWNER_PATH = "crop__farm__owner__user"

    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name="productions")
    season = models.CharField(max_length=40, help_text="e.g. Long rains 2026")
    expected_yield = models.DecimalField(max_digits=10, decimal_places=2)
    actual_yield = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    unit = models.CharField(max_length=10, choices=UNITS, default="kg")


class CropActivity(models.Model):
    OWNER_PATH = "crop__farm__owner__user"

    class Kind(models.TextChoices):
        FERTILIZER = "FERTILIZER", "Fertilizer application"
        IRRIGATION = "IRRIGATION", "Irrigation"
        PEST = "PEST", "Pest observation"
        DISEASE = "DISEASE", "Disease observation"
        WEEDING = "WEEDING", "Weeding"
        OTHER = "OTHER", "Other"

    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name="activities")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    date = models.DateField()
    description = models.TextField(blank=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)


class Harvest(models.Model):
    OWNER_PATH = "crop__farm__owner__user"

    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name="harvests")
    date = models.DateField()
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=10, choices=UNITS, default="kg")
    revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Sales value (KES)")
    notes = models.CharField(max_length=200, blank=True)