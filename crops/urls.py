from django.urls import path

from core.crud import crud_urls, module_index

from .models import Crop, CropActivity, CropProduction, Harvest

app_name = "crops"
NS, MODULE = "crops", "CROPS"

urlpatterns = [
    path("", module_index(MODULE, "Crop Farming", "bi-flower1", NS, [
        ("Crops", "crop", Crop),
        ("Activities", "activity", CropActivity),
        ("Harvests", "harvest", Harvest),
        ("Seasonal yields", "production", CropProduction),
    ]), name="index"),
]
urlpatterns += crud_urls(
    "crop", Crop, ["farm", "name", "variety", "land_size_acres", "planting_date", "expected_harvest_date", "status", "notes"],
    ["name", "variety", "land_size_acres", "planting_date", "status"], NS, "Crops", MODULE)
urlpatterns += crud_urls(
    "activity", CropActivity, ["crop", "kind", "date", "description", "cost"],
    ["crop", "kind", "date", "cost"], NS, "Crop Activities (fertilizer, irrigation, pests)", MODULE)
urlpatterns += crud_urls(
    "harvest", Harvest, ["crop", "date", "quantity", "unit", "revenue", "notes"],
    ["crop", "date", "quantity", "unit", "revenue"], NS, "Harvest Records", MODULE)
urlpatterns += crud_urls(
    "production", CropProduction, ["crop", "season", "expected_yield", "actual_yield", "unit"],
    ["crop", "season", "expected_yield", "actual_yield"], NS, "Seasonal Production", MODULE)