from django.db import models

from farms.models import Farm


class PoultryType(models.Model):
    name = models.CharField(max_length=60, unique=True)

    def __str__(self):
        return self.name


class PoultryBatch(models.Model):
    OWNER_PATH = "farm__owner__user"
    PURPOSES = [("LAYERS", "Layers (eggs)"), ("BROILERS", "Broilers (meat)"), ("DUAL", "Dual purpose")]

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="poultry_batches")
    poultry_type = models.ForeignKey(PoultryType, on_delete=models.PROTECT)
    batch_name = models.CharField(max_length=80)
    purpose = models.CharField(max_length=10, choices=PURPOSES, default="LAYERS")
    start_date = models.DateField()
    initial_count = models.PositiveIntegerField()
    current_count = models.PositiveIntegerField()

    class Meta:
        verbose_name_plural = "poultry batches"

    def __str__(self):
        return f"{self.batch_name} ({self.current_count} birds)"


class PoultryRecord(models.Model):
    OWNER_PATH = "batch__farm__owner__user"

    class Kind(models.TextChoices):
        FEED = "FEED", "Feed"
        VACCINATION = "VACCINATION", "Vaccination"
        MORTALITY = "MORTALITY", "Mortality"
        MEAT = "MEAT", "Meat production (kg)"
        EXPENSE = "EXPENSE", "Other expense"

    batch = models.ForeignKey(PoultryBatch, on_delete=models.CASCADE, related_name="records")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    date = models.DateField()
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0,
                                   help_text="kg of feed, number of birds, or kg of meat")
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.CharField(max_length=200, blank=True)


class EggProduction(models.Model):
    OWNER_PATH = "batch__farm__owner__user"

    batch = models.ForeignKey(PoultryBatch, on_delete=models.CASCADE, related_name="egg_records")
    date = models.DateField()
    eggs_collected = models.PositiveIntegerField()
    eggs_broken = models.PositiveIntegerField(default=0)