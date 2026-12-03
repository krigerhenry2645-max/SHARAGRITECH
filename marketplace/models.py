import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models

from core.constants import COUNTY_CHOICES, UNIT_CHOICES


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)
    is_input = models.BooleanField(default=False, help_text="A farm input (seeds, feeds...) rather than produce")
    income_category = models.CharField(max_length=10, default="PRODUCE")  # used by the wallet later

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["is_input", "name"]

    def __str__(self):
        return self.name


def product_image_path(instance, filename):
    """Store uploads under a random name so file names can't clash or be guessed."""
    ext = filename.rsplit(".", 1)[-1].lower()
    return f"products/{uuid.uuid4().hex}.{ext}"


class Product(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        SOLD_OUT = "SOLD_OUT", "Sold out"
        HIDDEN = "HIDDEN", "Hidden"

    class Type(models.TextChoices):
        PRODUCE = "PRODUCE", "Produce"
        INPUT = "INPUT", "Farm input"

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="products")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    quantity = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES, default="kg")
    county = models.CharField(max_length=50, choices=COUNTY_CHOICES)
    product_type = models.CharField(max_length=10, choices=Type.choices, default=Type.PRODUCE)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.AVAILABLE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "county"]), models.Index(fields=["category", "status"])]

    def save(self, *args, **kwargs):
        # The type comes from the category, and a product with no stock is automatically "sold out".
        self.product_type = self.Type.INPUT if self.category.is_input else self.Type.PRODUCE
        if self.status == self.Status.AVAILABLE and self.quantity <= 0:
            self.status = self.Status.SOLD_OUT
        super().save(*args, **kwargs)

    @property
    def in_stock(self):
        return self.status == self.Status.AVAILABLE and self.quantity > 0

    @property
    def main_image(self):
        first = self.images.first()
        return first.image if first else None

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to=product_image_path,
                              validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class ProductReview(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "user"], name="one_review_per_user_product")]
        ordering = ["-created_at"]