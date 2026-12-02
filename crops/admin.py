from django.contrib import admin

from .models import Crop, CropActivity, CropProduction, Harvest

for model in (Crop, CropActivity, CropProduction, Harvest):
    admin.site.register(model)