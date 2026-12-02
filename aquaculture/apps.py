from django.apps import AppConfig
from django.db.models.signals import post_migrate


def seed(sender, **kwargs):
    from .models import FishSpecies

    for name in ["Tilapia", "African catfish", "Common carp", "Rainbow trout", "Omena (Dagaa)"]:
        FishSpecies.objects.get_or_create(name=name)


class AquacultureConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "aquaculture"

    def ready(self):
        post_migrate.connect(seed, sender=self)