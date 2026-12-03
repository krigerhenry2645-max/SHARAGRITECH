from django.contrib import admin

from .models import Category, Product, ProductImage, ProductReview


class ImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "seller", "category", "price", "quantity", "county", "status")
    list_filter = ("status", "category", "county")
    search_fields = ("name",)
    inlines = [ImageInline]


admin.site.register(Category)
admin.site.register(ProductReview)