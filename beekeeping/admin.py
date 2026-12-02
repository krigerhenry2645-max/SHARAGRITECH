from django.contrib import admin

from .models import Apiary, Beehive, HiveInspection, HoneyHarvest

for model in (Apiary, Beehive, HiveInspection, HoneyHarvest):
    admin.site.register(model)