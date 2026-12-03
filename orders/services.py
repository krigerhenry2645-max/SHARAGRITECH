from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from marketplace.models import Product

from .models import Cart, Delivery, Order, OrderItem, SellerOrder

ONE = Decimal("1")


class OrderError(Exception):
    """A problem the buyer should be told about (out of stock, empty cart...)."""


def get_cart(user):
    return Cart.objects.get_or_create(user=user)[0]


@transaction.atomic
def create_order(user, phone, delivery_address, county):
    """Turn the cart into an order. Prices and stock come from the DATABASE, never from the browser.

    `atomic` means everything succeeds together or nothing is saved, so a failure halfway
    can never leave a half-made order or wrongly reduced stock.
    """
    cart = get_cart(user)
    items = list(cart.items.all())
    if not items:
        raise OrderError("Your cart is empty.")

    order = Order.objects.create(buyer=user, phone=phone, delivery_address=delivery_address, county=county)
    seller_orders = {}  # one SellerOrder per seller

    for ci in items:
        product = Product.objects.select_for_update().get(pk=ci.product_id)  # locks the row on real databases
        if product.seller_id == user.id:
            raise OrderError(f"You cannot buy your own product ({product.name}).")
        if not product.in_stock or ci.quantity > product.quantity:
            raise OrderError(f"Only {product.quantity} {product.unit} of {product.name} is available.")

        product.quantity -= ci.quantity          # reserve the stock
        product.save()

        so = seller_orders.get(product.seller_id)
        if so is None:
            so = seller_orders[product.seller_id] = SellerOrder.objects.create(order=order, seller=product.seller)

        # M-Pesa only accepts whole shillings, so each line is rounded to the nearest shilling.
        line = (product.price * ci.quantity).quantize(ONE, rounding=ROUND_HALF_UP)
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
def cancel_unpaid_order(order):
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
    return True


@transaction.atomic
def mark_paid(order):
    """Called ONLY after a verified payment. (In Step 12 M-Pesa calls this; for now a test button does.)"""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING_PAYMENT:
        return False
    order.status = Order.Status.PAID
    order.paid_at = timezone.now()
    order.save()
    for so in order.seller_orders.all():
        so.status = SellerOrder.Status.PROCESSING
        so.save()
        Delivery.objects.get_or_create(seller_order=so)
    return True


def ship(seller_order, note=""):
    if seller_order.status != SellerOrder.Status.PROCESSING:
        raise OrderError("Only paid orders can be shipped.")
    seller_order.status = SellerOrder.Status.SHIPPED
    seller_order.save()
    Delivery.objects.update_or_create(seller_order=seller_order,
                                      defaults={"status": "DISPATCHED", "note": note[:200]})


@transaction.atomic
def confirm_delivery(seller_order):
    """The buyer confirms receipt. (In Step 11 this will also release the seller's earnings.)"""
    so = SellerOrder.objects.select_for_update().select_related("order").get(pk=seller_order.pk)
    if so.status != SellerOrder.Status.SHIPPED:
        raise OrderError("This delivery cannot be confirmed yet.")
    so.status = SellerOrder.Status.DELIVERED
    so.save()
    Delivery.objects.filter(seller_order=so).update(status="DELIVERED")
    order = so.order
    if not order.seller_orders.exclude(status=SellerOrder.Status.DELIVERED).exists():
        order.status = Order.Status.COMPLETED
        order.save()