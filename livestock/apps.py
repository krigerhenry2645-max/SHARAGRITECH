from django.apps import AppConfig
from django.db.models.signals import post_migrate


def seed(sender, **kwargs):
    from .models import LivestockSpecies

    for name in ["Dairy cattle", "Beef cattle", "Goat", "Sheep", "Pig", "Rabbit", "Donkey", "Camel"]:
        LivestockSpecies.objects.get_or_create(name=name)


class LivestockConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "livestock"

    def ready(self):
        post_migrate.connect(seed, sender=self)