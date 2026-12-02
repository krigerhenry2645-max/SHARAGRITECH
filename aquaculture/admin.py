from django.contrib import admin

from .models import FishBatch, FishHarvest, FishPond, FishRecord, FishSpecies

for model in (FishBatch, FishHarvest, FishPond, FishRecord, FishSpecies):
    admin.site.register(model)