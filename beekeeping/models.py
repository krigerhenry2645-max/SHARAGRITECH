from django.db import models

from farms.models import Farm


class Apiary(models.Model):
    OWNER_PATH = "farm__owner__user"

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="apiaries")
    name = models.CharField(max_length=80)
    location_note = models.CharField(max_length=150, blank=True)

    class Meta:
        verbose_name_plural = "apiaries"

    def __str__(self):
        return self.name


class Beehive(models.Model):
    OWNER_PATH = "apiary__farm__owner__user"
    HIVE_TYPES = [("LANGSTROTH", "Langstroth"), ("KTBH", "Kenya Top Bar (KTBH)"), ("LOG", "Log hive"), ("OTHER", "Other")]

    apiary = models.ForeignKey(Apiary, on_delete=models.CASCADE, related_name="hives")
    identifier = models.CharField(max_length=40)
    hive_type = models.CharField(max_length=12, choices=HIVE_TYPES, default="KTBH")
    colony_status = models.CharField(max_length=12, default="ACTIVE",
                                     choices=[("ACTIVE", "Colonised"), ("EMPTY", "Empty"), ("WEAK", "Weak colony")])
    installed_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.identifier} ({self.apiary})"


class HiveInspection(models.Model):
    OWNER_PATH = "hive__apiary__farm__owner__user"

    hive = models.ForeignKey(Beehive, on_delete=models.CASCADE, related_name="inspections")
    date = models.DateField()
    colony_strength = models.CharField(max_length=10, default="MEDIUM",
                                       choices=[("STRONG", "Strong"), ("MEDIUM", "Medium"), ("WEAK", "Weak")])
    pests_observed = models.CharField(max_length=150, blank=True, help_text="e.g. ants, wax moth, small hive beetle")
    expense = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)


class HoneyHarvest(models.Model):
    OWNER_PATH = "hive__apiary__farm__owner__user"

    hive = models.ForeignKey(Beehive, on_delete=models.CASCADE, related_name="harvests")
    date = models.DateField()
    honey_kg = models.DecimalField(max_digits=8, decimal_places=2)
    beeswax_kg = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0)