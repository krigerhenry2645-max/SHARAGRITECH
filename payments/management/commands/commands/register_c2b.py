from django.core.management.base import BaseCommand

from payments import daraja
from payments.services import callback_url


class Command(BaseCommand):
    help = "Register the C2B validation and confirmation URLs with Safaricom."

    def handle(self, *args, **options):
        self.stdout.write(str(daraja.register_c2b(callback_url("c2b_validation"), callback_url("c2b_confirmation"))))