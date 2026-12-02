from django.urls import path

from core.crud import crud_urls, module_index

from .models import EggProduction, PoultryBatch, PoultryRecord

app_name = "poultry"
NS, MODULE = "poultry", "POULTRY"

urlpatterns = [
    path("", module_index(MODULE, "Poultry Farming", "bi-egg-fried", NS, [
        ("Batches", "batch", PoultryBatch),
        ("Feed, vaccination & mortality", "record", PoultryRecord),
        ("Egg production", "eggs", EggProduction),
    ]), name="index"),
]
urlpatterns += crud_urls(
    "batch", PoultryBatch, ["farm", "poultry_type", "batch_name", "purpose", "start_date", "initial_count", "current_count"],
    ["batch_name", "poultry_type", "purpose", "initial_count", "current_count"], NS, "Poultry Batches", MODULE)
urlpatterns += crud_urls(
    "record", PoultryRecord, ["batch", "kind", "date", "quantity", "cost", "notes"],
    ["batch", "kind", "date", "quantity", "cost"], NS, "Poultry Records", MODULE)
urlpatterns += crud_urls(
    "eggs", EggProduction, ["batch", "date", "eggs_collected", "eggs_broken"],
    ["batch", "date", "eggs_collected", "eggs_broken"], NS, "Egg Production", MODULE)