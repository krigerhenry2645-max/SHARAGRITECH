from wallet.services import balances
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.permissions import role_required
from marketplace.models import Product

from . import services
from .forms import CheckoutForm, QuantityForm
from .models import CartItem, Order, SellerOrder

BUYING_ROLES = ("FARMER", "BUYER", "PROVIDER", "COOP_ADMIN")


@role_required(*BUYING_ROLES)
def cart_view(request):
    cart = services.get_cart(request.user)
    items = cart.items.select_related("product", "product__seller").prefetch_related("product__images")
    return render(request, "orders/cart.html", {"items": items, "total": cart.total})


@role_required(*BUYING_ROLES)
@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    form = QuantityForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a valid quantity.")
        return redirect("marketplace:product_detail", pk=product.pk)

    qty = form.cleaned_data["quantity"]
    if product.seller_id == request.user.id:
        messages.error(request, "You cannot buy your own product.")
    elif not product.in_stock:
        messages.error(request, "This product is not available.")
    else:
        cart = services.get_cart(request.user)
        item, _ = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"quantity": 0})
        new_qty = item.quantity + qty
        if new_qty > product.quantity:
            messages.error(request, f"Only {product.quantity} {product.unit} available.")
            if item.quantity == 0:
                item.delete()
        else:
            item.quantity = new_qty
            item.save()
            messages.success(request, f"{product.name} added to your cart.")
            return redirect("orders:cart")
    return redirect("marketplace:product_detail", pk=product.pk)


@role_required(*BUYING_ROLES)
@require_POST
def cart_update(request, item_id):
    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)  # only YOUR cart items
    form = QuantityForm(request.POST)
    if form.is_valid() and form.cleaned_data["quantity"] <= item.product.quantity:
        item.quantity = form.cleaned_data["quantity"]
        item.save()
    else:
        messages.error(request, f"Quantity must be between 0.01 and {item.product.quantity} {item.product.unit}.")
    return redirect("orders:cart")


@role_required(*BUYING_ROLES)
@require_POST
def cart_remove(request, item_id):
    get_object_or_404(CartItem, pk=item_id, cart__user=request.user).delete()
    return redirect("orders:cart")


@role_required(*BUYING_ROLES)
def checkout(request):
    cart = services.get_cart(request.user)
    if not cart.items.exists():
        messages.info(request, "Your cart is empty.")
        return redirect("marketplace:product_list")

    initial = {"phone": request.user.phone_number}
    buyer_profile = getattr(request.user, "buyer_profile", None)
    farmer_profile = getattr(request.user, "farmer_profile", None)
    if buyer_profile:
        initial.update(county=buyer_profile.county, delivery_address=buyer_profile.delivery_address)
    if farmer_profile:
        initial.update(county=farmer_profile.county)

    form = CheckoutForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            order = services.create_order(request.user, **form.cleaned_data)
        except services.OrderError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Order #{order.pk} created.")
            return redirect("orders:order_detail", pk=order.pk)
    return render(request, "orders/checkout.html", {
        "form": form, "items": cart.items.select_related("product"), "total": cart.total})


@role_required(*BUYING_ROLES)
def order_list(request):
    return render(request, "orders/order_list.html", {"orders": Order.objects.filter(buyer=request.user)})


@role_required(*BUYING_ROLES)
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk, buyer=request.user)
    sellers = order.seller_orders.select_related("seller", "delivery").prefetch_related("items")
    return render(request, "orders/order_detail.html", {
        "order": order, "seller_orders": sellers, "dev_tools": settings.DEBUG,
        "deposit": balances(request.user.wallet)["deposit"]})

@role_required(*BUYING_ROLES)
@require_POST
def pay_wallet(request, pk):
    order = get_object_or_404(Order, pk=pk, buyer=request.user)
    try:
        services.pay_with_wallet(order, request.user)
        messages.success(request, "Paid from your wallet credit.")
    except services.OrderError as exc:
        messages.error(request, str(exc))
    return redirect("orders:order_detail", pk=order.pk)

@role_required(*BUYING_ROLES)
@require_POST
def cancel_order(request, pk):
    order = get_object_or_404(Order, pk=pk, buyer=request.user)
    if services.cancel_unpaid_order(order):
        messages.info(request, "Order cancelled and stock returned.")
    else:
        messages.error(request, "Only unpaid orders can be cancelled.")
    return redirect("orders:order_list")


@role_required(*BUYING_ROLES)
@require_POST
def confirm_delivery(request, pk):
    so = get_object_or_404(SellerOrder, pk=pk, order__buyer=request.user)
    try:
        services.confirm_delivery(so)
        messages.success(request, "Delivery confirmed. Thank you!")
    except services.OrderError as exc:
        messages.error(request, str(exc))
    return redirect("orders:order_detail", pk=so.order_id)


@role_required(*BUYING_ROLES)
@require_POST
def dev_mark_paid(request, pk):
    """TEMPORARY: simulates an external payment so you can test the wallet. Deleted in Step 12."""
    if not settings.DEBUG:
        raise PermissionDenied
    order = get_object_or_404(Order, pk=pk, buyer=request.user)
    if services.settle_order(order, f"DEVPAY-{order.pk}", f"TEST ONLY payment for order #{order.pk}"):
        messages.warning(request, "TEST ONLY: payment simulated.")
    return redirect("orders:order_detail", pk=order.pk)

# ---------------- seller side ----------------

@role_required("FARMER", "ADMIN")
def sales_list(request):
    sales = SellerOrder.objects.filter(seller=request.user).exclude(status="CANCELLED").select_related("order")
    return render(request, "orders/sales_list.html", {"sales": sales})


@role_required("FARMER", "ADMIN")
def sales_detail(request, pk):
    so = get_object_or_404(SellerOrder.objects.select_related("order", "order__buyer"), pk=pk, seller=request.user)
    if request.method == "POST":
        try:
            services.ship(so, request.POST.get("note", ""))
            messages.success(request, "Marked as shipped.")
        except services.OrderError as exc:
            messages.error(request, str(exc))
        return redirect("orders:sales_detail", pk=pk)
    return render(request, "orders/sales_detail.html", {"so": so, "items": so.items.all()})