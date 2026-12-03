from django.urls import path

from core.crud import crud_urls

from . import views
from .models import FarmExpense, FarmIncome

app_name = "wallet"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("deposit/", views.deposit, name="deposit"),
    path("withdraw/", views.withdraw, name="withdraw"),
    path("admin/withdrawals/", views.admin_withdrawals, name="admin_withdrawals"),
    path("admin/withdrawals/<int:pk>/approve/", views.withdrawal_approve, name="withdrawal_approve"),
    path("admin/withdrawals/<int:pk>/reject/", views.withdrawal_reject, name="withdrawal_reject"),
    path("admin/transactions/", views.admin_transactions, name="admin_transactions"),
    path("admin/transactions/<int:pk>/reverse/", views.reverse, name="reverse"),
]
urlpatterns += crud_urls("income", FarmIncome, ["category", "description", "amount", "date"],
                         ["date", "category", "description", "amount"], "wallet", "Farm Income", owner_field="farmer")
urlpatterns += crud_urls("expense", FarmExpense, ["category", "description", "amount", "date"],
                         ["date", "category", "description", "amount"], "wallet", "Farm Expenses", owner_field="farmer")