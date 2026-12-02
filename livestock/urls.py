from django.urls import path

from core.crud import crud_urls, module_index

from .models import Animal, AnimalHealthRecord, AnimalProduction

app_name = "livestock"
NS, MODULE = "livestock", "LIVESTOCK"

urlpatterns = [
    path("", module_index(MODULE, "Livestock Farming", "bi-piggy-bank", NS, [
        ("Animals", "animal", Animal),
        ("Health, breeding & births", "health", AnimalHealthRecord),
        ("Production (milk etc.)", "production", AnimalProduction),
    ]), name="index"),
]
urlpatterns += crud_urls(
    "animal", Animal, ["farm", "species", "breed", "tag_number", "sex", "birth_date", "status", "status_date", "sale_price"],
    ["tag_number", "species", "breed", "sex", "status"], NS, "Animals", MODULE)
urlpatterns += crud_urls(
    "health", AnimalHealthRecord, ["animal", "kind", "date", "description", "cost"],
    ["animal", "kind", "date", "cost"], NS, "Vaccination, Veterinary, Breeding & Birth Records", MODULE)
urlpatterns += crud_urls(
    "production", AnimalProduction, ["animal", "date", "product", "quantity", "unit"],
    ["animal", "date", "product", "quantity", "unit"], NS, "Animal Production", MODULE)