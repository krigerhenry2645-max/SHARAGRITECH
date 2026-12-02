from django.urls import path

from core.crud import crud_urls, module_index

from .models import FishBatch, FishHarvest, FishPond, FishRecord

app_name = "aquaculture"
NS, MODULE = "aquaculture", "AQUACULTURE"

urlpatterns = [
    path("", module_index(MODULE, "Fish Farming", "bi-water", NS, [
        ("Ponds & tanks", "pond", FishPond),
        ("Stocking batches", "batch", FishBatch),
        ("Feeding, water, mortality, growth", "record", FishRecord),
        ("Harvests", "harvest", FishHarvest),
    ]), name="index"),
]
urlpatterns += crud_urls(
    "pond", FishPond, ["farm", "name", "kind", "size_m2"],
    ["name", "kind", "size_m2"], NS, "Ponds & Tanks", MODULE)
urlpatterns += crud_urls(
    "batch", FishBatch, ["pond", "species", "stocked_date", "fingerlings", "fingerling_cost"],
    ["pond", "species", "stocked_date", "fingerlings"], NS, "Fish Stocking", MODULE)
urlpatterns += crud_urls(
    "record", FishRecord, ["batch", "kind", "date", "value", "cost", "notes"],
    ["batch", "kind", "date", "value", "cost"], NS, "Fish Records", MODULE)
urlpatterns += crud_urls(
    "harvest", FishHarvest, ["batch", "date", "weight_kg", "revenue"],
    ["batch", "date", "weight_kg", "revenue"], NS, "Fish Harvests", MODULE)