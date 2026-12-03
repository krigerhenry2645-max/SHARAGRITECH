from django.contrib import admin

from .models import MpesaCallback, MpesaPayment, MpesaPayout, MpesaTransaction


@admin.register(MpesaPayment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "purpose", "amount", "status", "simulated", "created_at")
    list_filter = ("status", "purpose", "simulated")


admin.site.register(MpesaTransaction)
admin.site.register(MpesaCallback)
admin.site.register(MpesaPayout)