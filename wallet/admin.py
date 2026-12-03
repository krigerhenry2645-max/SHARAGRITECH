from django.contrib import admin

from .models import FarmExpense, FarmIncome, Wallet, WalletEntry, WalletTransaction, WithdrawalRequest


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WalletTransaction)
class TransactionAdmin(ReadOnlyAdmin):
    list_display = ("reference", "kind", "amount", "created_at")
    list_filter = ("kind",)
    search_fields = ("reference",)


@admin.register(WalletEntry)
class EntryAdmin(ReadOnlyAdmin):
    list_display = ("transaction", "wallet", "account", "direction", "amount")
    list_filter = ("account", "direction")


@admin.register(Wallet)
class WalletAdmin(ReadOnlyAdmin):
    list_display = ("user", "created_at")


admin.site.register(WithdrawalRequest)
admin.site.register(FarmIncome)
admin.site.register(FarmExpense)