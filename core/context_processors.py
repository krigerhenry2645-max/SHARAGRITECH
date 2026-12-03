def site_context(request):
    """Variables available in every template (here: the number of items in the cart)."""
    context = {"cart_count": 0}
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and user.role != "ADMIN":
        from orders.models import CartItem
        context["cart_count"] = CartItem.objects.filter(cart__user=user).count()
    return context