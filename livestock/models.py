from django.db import models

from farms.models import Farm


class LivestockSpecies(models.Model):
    """Lookup list (cattle, goat...). The administrator can add more in the admin site."""
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        verbose_name_plural = "livestock species"

    def __str__(self):
        return self.name


class Animal(models.Model):
    OWNER_PATH = "farm__owner__user"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SOLD = "SOLD", "Sold"
        DEAD = "DEAD", "Dead"

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="animals")
    species = models.ForeignKey(LivestockSpecies, on_delete=models.PROTECT)
    breed = models.CharField(max_length=80, blank=True)
    tag_number = models.CharField("identification tag", max_length=40)
    sex = models.CharField(max_length=1, choices=[("F", "Female"), ("M", "Male")])
    birth_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ACTIVE)
    status_date = models.DateField(null=True, blank=True, help_text="Date of sale or death, if applicable")
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["farm", "tag_number"], name="uniq_animal_tag_per_farm")]

    def __str__(self):
        return f"{self.species} #{self.tag_number}"


class AnimalHealthRecord(models.Model):
    OWNER_PATH = "animal__farm__owner__user"

    class Kind(models.TextChoices):
        VACCINATION = "VACCINATION", "Vaccination"
        VET = "VET", "Veterinary visit"
        BREEDING = "BREEDING", "Breeding"
        BIRTH = "BIRTH", "Birth"
        TREATMENT = "TREATMENT", "Treatment"

    animal = models.ForeignKey(Animal, on_delete=models.CASCADE, related_name="health_records")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    date = models.DateField()
    description = models.TextField(blank=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)


class AnimalProduction(models.Model):
    OWNER_PATH = "animal__farm__owner__user"

    animal = models.ForeignKey(Animal, on_delete=models.CASCADE, related_name="productions")
    date = models.DateField()
    product = models.CharField(max_length=30, default="Milk")
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=10, default="litre")