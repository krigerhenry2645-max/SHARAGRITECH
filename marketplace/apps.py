from django.apps import AppConfig
from django.db.models.signals import post_migrate


def seed(sender, **kwargs):
    from .models import Category

    data = [  # name, is a farm input?, income category
        ("Crops", False, "PRODUCE"), ("Vegetables", False, "PRODUCE"), ("Fruits", False, "PRODUCE"),
        ("Livestock", False, "LIVESTOCK"), ("Poultry", False, "LIVESTOCK"), ("Eggs", False, "EGGS"),
        ("Fish", False, "FISH"), ("Honey", False, "HONEY"), ("Dairy products", False, "LIVESTOCK"),
        ("Seeds", True, "OTHER"), ("Fertilizers", True, "OTHER"), ("Animal feeds", True, "OTHER"),
        ("Veterinary supplies", True, "OTHER"), ("Farming equipment", True, "OTHER"),
        ("Beekeeping equipment", True, "OTHER"), ("Fish farming equipment", True, "OTHER"),
    ]
    for name, is_input, income in data:
        Category.objects.get_or_create(name=name, defaults={"is_input": is_input, "income_category": income})


class MarketplaceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "marketplace"

    def ready(self):
        post_migrate.connect(seed, sender=self)