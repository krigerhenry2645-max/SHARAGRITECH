from django.contrib import admin

from .models import Animal, AnimalHealthRecord, AnimalProduction, LivestockSpecies

for model in (Animal, AnimalHealthRecord, AnimalProduction, LivestockSpecies):
    admin.site.register(model)