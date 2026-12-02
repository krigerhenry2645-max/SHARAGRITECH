from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import BuyerProfile, CustomUser, FarmerActivity, FarmerProfile, FarmingActivity


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("SHARAGRITECH", {"fields": ("role", "phone_number")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("SHARAGRITECH", {"fields": ("email", "role", "phone_number")}),)
    list_display = ("username", "email", "role", "is_active")
    list_filter = ("role", "is_active")


class FarmerActivityInline(admin.TabularInline):
    model = FarmerActivity
    extra = 0


@admin.register(FarmerProfile)
class FarmerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "farm_name", "county", "sub_county")
    list_filter = ("county",)
    inlines = [FarmerActivityInline]


admin.site.register(FarmingActivity)
admin.site.register(BuyerProfile)