from django.apps import AppConfig
from django.db.models.signals import post_migrate


def backfill_wallets(sender, **kwargs):
    """After `migrate`, give a wallet to any existing user that doesn't have one yet."""
    from django.contrib.auth import get_user_model

    from .models import Wallet

    for user in get_user_model().objects.filter(wallet__isnull=True):
        Wallet.objects.create(user=user)


class WalletConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "wallet"

    def ready(self):
        from django.conf import settings
        from django.db.models.signals import post_save

        from .models import Wallet

        def create_wallet(sender, instance, created, **kwargs):
            if created:
                Wallet.objects.get_or_create(user=instance)

        post_save.connect(create_wallet, sender=settings.AUTH_USER_MODEL, dispatch_uid="create_wallet")
        post_migrate.connect(backfill_wallets, sender=self)