from django.contrib import admin

from .models import EggProduction, PoultryBatch, PoultryRecord, PoultryType

for model in (EggProduction, PoultryBatch, PoultryRecord, PoultryType):
    admin.site.register(model)