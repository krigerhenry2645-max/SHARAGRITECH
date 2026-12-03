from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from marketplace.models import Product
from wallet import services as ledger
from wallet.models import FarmIncome

from .models import Cart, Delivery, Order, OrderItem, SellerOrder

A = ledger.A
ONE = Decimal("1")


class OrderError(Exception):
    """A problem the buyer should be told about (out of stock, empty cart...)."""


def get_cart(user):
    return Cart.objects.get_or_create(user=user)[0]


@transaction.atomic
def create_order(user, phone, delivery_address, county):
    """Turn the cart into an order. Prices and stock come from the DATABASE, never from the browser."""
    cart = get_cart(user)
    items = list(cart.items.all())
    if not items:
        raise OrderError("Your cart is empty.")

    order = Order.objects.create(buyer=user, phone=phone, delivery_address=delivery_address, county=county)
    seller_orders = {}

    for ci in items:
        product = Product.objects.select_for_update().get(pk=ci.product_id)
        if product.seller_id == user.id:
            raise OrderError(f"You cannot buy your own product ({product.name}).")
        if not product.in_stock or ci.quantity > product.quantity:
            raise OrderError(f"Only {product.quantity} {product.unit} of {product.name} is available.")

        product.quantity -= ci.quantity
        product.save()

        so = seller_orders.get(product.seller_id)
        if so is None:
            so = seller_orders[product.seller_id] = SellerOrder.objects.create(order=order, seller=product.seller)

        line = (product.price * ci.quantity).quantize(ONE, rounding=ROUND_HALF_UP)  # whole shillings for M-Pesa
        OrderItem.objects.create(order=order, seller_order=so, product=product, product_name=product.name,
                                 unit=product.unit, unit_price=product.price, quantity=ci.quantity, line_total=line)
        so.subtotal += line

    for so in seller_orders.values():
        so.save()
    order.total = sum((so.subtotal for so in seller_orders.values()), Decimal("0"))
    order.save()
    cart.items.all().delete()
    return order


@transaction.atomic
def cancel_unpaid_order(order, reason="Cancelled"):
    """Cancel an unpaid order and put its stock back on the shelf."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING_PAYMENT:
        return False
    for item in order.items.select_related("product"):
        if item.product_id:
            product = Product.objects.select_for_update().get(pk=item.product_id)
            product.quantity += item.quantity
            if product.status == Product.Status.SOLD_OUT:
                product.status = Product.Status.AVAILABLE
            product.save()
    order.status = Order.Status.CANCELLED
    order.save()
    order.seller_orders.update(status=SellerOrder.Status.CANCELLED)
    order.payments.filter(status__in=["INITIATED", "PENDING"]).update(status="CANCELLED", result_desc=reason)
    return True


def _activate_paid_order(order):
    order.status = Order.Status.PAID
    order.paid_at = timezone.now()
    order.save()
    for so in order.seller_orders.all():
        so.status = SellerOrder.Status.PROCESSING
        so.save()
        Delivery.objects.get_or_create(seller_order=so)


def _seller_pending_credits(order):
    """Each seller's share goes to their PENDING (not yet withdrawable) account."""
    return [(so.seller.wallet, A.PENDING, "CR", so.subtotal) for so in order.seller_orders.select_related("seller")]


@transaction.atomic
def settle_order(order, reference, description):
    """Record a VERIFIED external payment for the order. M-Pesa will call this in Step 12."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING_PAYMENT:
        return False
    lines = [(None, A.MPESA, "DR", order.total)] + _seller_pending_credits(order)
    ledger.post(reference, "ORDER_PAYMENT", description, lines)
    _activate_paid_order(order)
    return True


@transaction.atomic
def pay_with_wallet(order, user):
    """Pay from the buyer's deposited credit."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.buyer_id != user.id or order.status != Order.Status.PENDING_PAYMENT:
        raise OrderError("This order cannot be paid.")
    lines = [(user.wallet, A.DEPOSIT, "DR", order.total)] + _seller_pending_credits(order)
    try:
        ledger.post(f"ORDERWAL-{order.pk}", "ORDER_PAYMENT", f"Order #{order.pk} paid from wallet credit", lines)
    except ledger.InsufficientFunds:
        raise OrderError("Not enough wallet credit for this order.")
    _activate_paid_order(order)


def ship(seller_order, note=""):
    if seller_order.status != SellerOrder.Status.PROCESSING:
        raise OrderError("Only paid orders can be shipped.")
    seller_order.status = SellerOrder.Status.SHIPPED
    seller_order.save()
    Delivery.objects.update_or_create(seller_order=seller_order,
                                      defaults={"status": "DISPATCHED", "note": note[:200]})


@transaction.atomic
def confirm_delivery(seller_order):
    """Buyer confirms receipt: the seller's earnings move PENDING -> AVAILABLE and are logged as farm income."""
    so = SellerOrder.objects.select_for_update().select_related("seller", "order").get(pk=seller_order.pk)
    if so.status != SellerOrder.Status.SHIPPED:
        raise OrderError("This delivery cannot be confirmed yet.")

    wallet = so.seller.wallet
    ledger.post(f"RELEASE-{so.pk}", "RELEASE", f"Earnings released for order #{so.order_id}",
                [(wallet, A.PENDING, "DR", so.subtotal), (wallet, A.AVAILABLE, "CR", so.subtotal)])

    so.status = SellerOrder.Status.DELIVERED
    so.save()
    Delivery.objects.filter(seller_order=so).update(status="DELIVERED")

    profile = getattr(so.seller, "farmer_profile", None)
    if profile:  # record the sale in the farmer's income book (once only, thanks to source_ref)
        first = so.items.select_related("product__category").first()
        category = first.product.category.income_category if first and first.product else "OTHER"
        FarmIncome.objects.get_or_create(source_ref=f"SO-{so.pk}", defaults={
            "farmer": profile, "category": category, "amount": so.subtotal,
            "date": timezone.localdate(), "description": f"Marketplace order #{so.order_id}"})

    order = so.order
    if not order.seller_orders.exclude(status=SellerOrder.Status.DELIVERED).exists():
        order.status = Order.Status.COMPLETED
        order.save()