from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("order/<int:pk>/", views.order_pay, name="order_pay"),
    path("status/<int:pk>/", views.status_page, name="status"),
    path("status/<int:pk>/json/", views.status_json, name="status_json"),
    path("simulate/<int:pk>/<str:outcome>/", views.simulate_stk, name="simulate_stk"),
    path("monitor/", views.monitor, name="monitor"),
    path("monitor/reconcile/", views.reconcile, name="reconcile"),
    path("monitor/payout/<int:pk>/<str:outcome>/", views.simulate_payout, name="simulate_payout"),
    # Safaricom calls these. The secret in the path comes from your .env file.
    path("callback/stk/<str:secret>/", views.stk_callback, name="stk_callback"),
    path("callback/c2b/validation/<str:secret>/", views.c2b_validation, name="c2b_validation"),
    path("callback/c2b/confirmation/<str:secret>/", views.c2b_confirmation, name="c2b_confirmation"),
    path("callback/b2c/result/<str:secret>/", views.b2c_result, name="b2c_result"),
    path("callback/b2c/timeout/<str:secret>/", views.b2c_timeout, name="b2c_timeout"),
]