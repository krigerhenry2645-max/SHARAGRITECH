from django.urls import path

from . import views

app_name = "marketplace"

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("product/<int:pk>/", views.product_detail, name="product_detail"),
    path("sell/", views.product_create, name="product_create"),
    path("my-products/", views.my_products, name="my_products"),
    path("product/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("product/<int:pk>/remove/", views.product_remove, name="product_remove"),
    path("image/<int:pk>/delete/", views.image_delete, name="image_delete"),
]