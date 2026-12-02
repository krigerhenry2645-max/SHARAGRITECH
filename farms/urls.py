from core.crud import crud_urls

from .models import Farm

app_name = "farms"

urlpatterns = crud_urls(
    "farm", Farm,
    fields=["name", "county", "sub_county", "size_acres", "latitude", "longitude", "description"],
    columns=["name", "county", "sub_county", "size_acres"],
    ns="farms", title="My Farms", owner_field="owner",
)