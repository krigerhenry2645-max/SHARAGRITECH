from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from orders.models import Order
from orders.services import cancel_unpaid_order
from payments.services import reconcile_pending


class Command(BaseCommand):
    help = "Ask Safaricom about pending payments and cancel unpaid orders older than 30 minutes."

    def handle(self, *args, **options):
        queried = reconcile_pending()
        cutoff = timezone.now() - timedelta(minutes=30)
        expired = 0
        for order in Order.objects.filter(status="PENDING_PAYMENT", created_at__lt=cutoff):
            if not order.payments.filter(status="PENDING").exists() and cancel_unpaid_order(order, "Expired"):
                expired += 1
        self.stdout.write(self.style.SUCCESS(f"Queried {queried} payment(s); expired {expired} unpaid order(s)."))