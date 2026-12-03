from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("core.urls")),
    path("farms/", include("farms.urls")),
    path("crops/", include("crops.urls")),
    path("livestock/", include("livestock.urls")),
    path("poultry/", include("poultry.urls")),
    path("aquaculture/", include("aquaculture.urls")),
    path("beekeeping/", include("beekeeping.urls")),
    path("marketplace/", include("marketplace.urls")),
    path("orders/", include("orders.urls")),
    path("wallet/", include("wallet.urls")),
    path("payments/", include("payments.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)