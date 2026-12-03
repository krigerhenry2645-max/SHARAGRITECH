
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.constants import COUNTY_CHOICES
from core.permissions import role_required

from orders.models import OrderItem

from .forms import ProductForm, ReviewForm
from .models import Category, Product, ProductImage, ProductReview
SELLER_ROLES = ("FARMER", "ADMIN")


def product_list(request):
    """Public page: search and filter every available product."""
    products = (Product.objects.filter(status=Product.Status.AVAILABLE, quantity__gt=0)
                .select_related("category", "seller").prefetch_related("images"))
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "").strip()
    county = request.GET.get("county", "").strip()
    ptype = request.GET.get("type", "").strip()

    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if cat.isdigit():
        products = products.filter(category_id=cat)
    if county:
        products = products.filter(county=county)
    if ptype in ("PRODUCE", "INPUT"):
        products = products.filter(product_type=ptype)

    page = Paginator(products, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)  # keep the filters when moving between pages
    return render(request, "marketplace/product_list.html", {
        "page_obj": page, "categories": Category.objects.all(), "counties": COUNTY_CHOICES,
        "q": q, "cat": cat, "county": county, "ptype": ptype, "querystring": params.urlencode()})


def product_detail(request, pk):
    product = get_object_or_404(Product.objects.select_related("category", "seller"), pk=pk)
    if product.status == Product.Status.HIDDEN and product.seller_id != getattr(request.user, "id", None):
        raise PermissionDenied

    # Only buyers whose delivery was confirmed may review (and never the seller).
    can_review = (request.user.is_authenticated and product.seller_id != request.user.id
                  and OrderItem.objects.filter(order__buyer=request.user, product=product,
                                               seller_order__status="DELIVERED").exists())
    form = ReviewForm(request.POST or None) if can_review else None
    if form and request.method == "POST" and form.is_valid():
        ProductReview.objects.update_or_create(product=product, user=request.user, defaults=form.cleaned_data)
        messages.success(request, "Thanks for your review!")
        return redirect("marketplace:product_detail", pk=pk)

    return render(request, "marketplace/product_detail.html", {
        "product": product,
        "reviews": product.reviews.select_related("user"),
        "avg_rating": product.reviews.aggregate(a=Avg("rating"))["a"],
        "review_form": form,
    })

def _save_images(product, files):
    for f in files:
        ProductImage.objects.create(product=product, image=f)


@role_required(*SELLER_ROLES)
def product_create(request):
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = form.save(commit=False)
        product.seller = request.user  # always the logged-in user, never taken from the form
        product.save()
        _save_images(product, form.cleaned_data["images"])
        messages.success(request, "Product listed on the marketplace.")
        return redirect("marketplace:my_products")
    return render(request, "marketplace/product_form.html", {"form": form, "title": "List a Product"})


@role_required(*SELLER_ROLES)
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk, seller=request.user)  # 404 if it isn't yours
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        _save_images(product, form.cleaned_data["images"])
        messages.success(request, "Product updated.")
        return redirect("marketplace:my_products")
    return render(request, "marketplace/product_form.html", {"form": form, "title": "Edit Product", "product": product})


@role_required(*SELLER_ROLES)
@require_POST
def product_remove(request, pk):
    """Hides the listing instead of deleting it, so past orders keep their history."""
    product = get_object_or_404(Product, pk=pk, seller=request.user)
    product.status = Product.Status.HIDDEN
    product.save()
    messages.success(request, "Product removed from the marketplace.")
    return redirect("marketplace:my_products")


@role_required(*SELLER_ROLES)
@require_POST
def image_delete(request, pk):
    image = get_object_or_404(ProductImage, pk=pk, product__seller=request.user)
    product_id = image.product_id
    image.delete()
    return redirect("marketplace:product_edit", pk=product_id)


@role_required(*SELLER_ROLES)
def my_products(request):
    products = (Product.objects.filter(seller=request.user).exclude(status="HIDDEN")
                .select_related("category").prefetch_related("images"))
    return render(request, "marketplace/my_products.html", {"products": products})