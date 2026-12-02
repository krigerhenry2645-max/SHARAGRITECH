from django.apps import AppConfig
from django.db.models.signals import post_migrate


def seed_activities(sender, **kwargs):
    """Runs after every `migrate`; creates the five activities if they are missing."""
    from .models import FarmingActivity

    data = [
        ("CROPS", "Crop Farming", "bi-flower1", "crops:index"),
        ("LIVESTOCK", "Livestock Farming", "bi-piggy-bank", "livestock:index"),
        ("POULTRY", "Poultry Farming", "bi-egg-fried", "poultry:index"),
        ("AQUACULTURE", "Fish Farming", "bi-water", "aquaculture:index"),
        ("BEEKEEPING", "Beekeeping", "bi-hexagon", "beekeeping:index"),
    ]
    for code, name, icon, url in data:
        FarmingActivity.objects.get_or_create(code=code, defaults={"name": name, "icon": icon, "url_name": url})


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        post_migrate.connect(seed_activities, sender=self)