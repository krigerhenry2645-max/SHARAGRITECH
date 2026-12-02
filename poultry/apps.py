from django.apps import AppConfig
from django.db.models.signals import post_migrate


def seed(sender, **kwargs):
    from .models import PoultryType

    for name in ["Chicken (improved kienyeji)", "Chicken (layers)", "Chicken (broilers)",
                 "Turkey", "Duck", "Quail", "Guinea fowl"]:
        PoultryType.objects.get_or_create(name=name)


class PoultryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "poultry"

    def ready(self):
        post_migrate.connect(seed, sender=self)