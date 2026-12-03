from django.contrib import admin

from .models import Cart, CartItem, Delivery, Order, OrderItem, SellerOrder


class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "buyer", "total", "status", "created_at")
    list_filter = ("status",)
    inlines = [ItemInline]


admin.site.register(SellerOrder)
admin.site.register(Delivery)
admin.site.register(Cart)
admin.site.register(CartItem)