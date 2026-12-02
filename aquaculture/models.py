from django.db import models

from farms.models import Farm


class FishSpecies(models.Model):
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        verbose_name_plural = "fish species"

    def __str__(self):
        return self.name


class FishPond(models.Model):
    OWNER_PATH = "farm__owner__user"

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="ponds")
    name = models.CharField(max_length=80, help_text="Pond or tank name")
    kind = models.CharField(max_length=6, choices=[("POND", "Pond"), ("TANK", "Tank")], default="POND")
    size_m2 = models.DecimalField("size (m²)", max_digits=10, decimal_places=2)

    def __str__(self):
        return self.name


class FishBatch(models.Model):
    OWNER_PATH = "pond__farm__owner__user"

    pond = models.ForeignKey(FishPond, on_delete=models.CASCADE, related_name="batches")
    species = models.ForeignKey(FishSpecies, on_delete=models.PROTECT)
    stocked_date = models.DateField()
    fingerlings = models.PositiveIntegerField()
    fingerling_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        verbose_name_plural = "fish batches"

    def __str__(self):
        return f"{self.species} in {self.pond} ({self.stocked_date})"


class FishRecord(models.Model):
    OWNER_PATH = "batch__pond__farm__owner__user"

    class Kind(models.TextChoices):
        FEEDING = "FEEDING", "Feeding (kg)"
        WATER = "WATER", "Water quality (pH)"
        MORTALITY = "MORTALITY", "Mortality (fish)"
        GROWTH = "GROWTH", "Growth sample (avg g)"

    batch = models.ForeignKey(FishBatch, on_delete=models.CASCADE, related_name="records")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    date = models.DateField()
    value = models.DecimalField(max_digits=10, decimal_places=2)
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.CharField(max_length=200, blank=True)


class FishHarvest(models.Model):
    OWNER_PATH = "batch__pond__farm__owner__user"

    batch = models.ForeignKey(FishBatch, on_delete=models.CASCADE, related_name="harvests")
    date = models.DateField()
    weight_kg = models.DecimalField(max_digits=10, decimal_places=2)
    revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0)