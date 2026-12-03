from django import forms

from core.forms import StyledFormMixin

from .models import Product

MAX_IMAGES = 6
MAX_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    """An image field that accepts several files and validates each one is a real image."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        return [single_clean(f, initial) for f in files]


class ProductForm(StyledFormMixin, forms.ModelForm):
    images = MultipleImageField(
        required=False, help_text=f"Up to {MAX_IMAGES} images (JPG, PNG or WEBP, max 2 MB each).")

    class Meta:
        model = Product
        fields = ["name", "category", "description", "price", "quantity", "unit", "county", "status"]

    def clean_images(self):
        files = self.cleaned_data.get("images") or []
        existing = self.instance.images.count() if self.instance.pk else 0
        if existing + len(files) > MAX_IMAGES:
            raise forms.ValidationError(f"A product can have at most {MAX_IMAGES} images.")
        for f in files:
            if f.size > MAX_IMAGE_BYTES:
                raise forms.ValidationError(f"{f.name} is larger than 2 MB.")
        return files


from .models import ProductReview


class ReviewForm(StyledFormMixin, forms.ModelForm):
    rating = forms.IntegerField(min_value=1, max_value=5)

    class Meta:
        model = ProductReview
        fields = ["rating", "comment"]