from django.urls import path

from core.crud import crud_urls, module_index

from .models import Apiary, Beehive, HiveInspection, HoneyHarvest

app_name = "beekeeping"
NS, MODULE = "beekeeping", "BEEKEEPING"

urlpatterns = [
    path("", module_index(MODULE, "Beekeeping", "bi-hexagon", NS, [
        ("Apiaries", "apiary", Apiary),
        ("Beehives", "hive", Beehive),
        ("Hive inspections", "inspection", HiveInspection),
        ("Honey & wax harvests", "harvest", HoneyHarvest),
    ]), name="index"),
]
urlpatterns += crud_urls(
    "apiary", Apiary, ["farm", "name", "location_note"],
    ["name", "farm", "location_note"], NS, "Apiaries", MODULE)
urlpatterns += crud_urls(
    "hive", Beehive, ["apiary", "identifier", "hive_type", "colony_status", "installed_date"],
    ["identifier", "apiary", "hive_type", "colony_status"], NS, "Beehives", MODULE)
urlpatterns += crud_urls(
    "inspection", HiveInspection, ["hive", "date", "colony_strength", "pests_observed", "expense", "notes"],
    ["hive", "date", "colony_strength", "pests_observed"], NS, "Hive Inspections", MODULE)
urlpatterns += crud_urls(
    "harvest", HoneyHarvest, ["hive", "date", "honey_kg", "beeswax_kg", "revenue"],
    ["hive", "date", "honey_kg", "beeswax_kg", "revenue"], NS, "Honey & Beeswax Harvests", MODULE)