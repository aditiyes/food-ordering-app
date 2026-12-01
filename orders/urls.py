from django.urls import path

from .views import (
    CheckoutView,
    OrderHistoryView,
    OrderPaymentView,
    OrderTrackingView,
    order_status,
)

app_name = "orders"

urlpatterns = [
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("payment/<int:pk>/", OrderPaymentView.as_view(), name="payment"),
    path("history/", OrderHistoryView.as_view(), name="history"),
    path("track/<int:pk>/", OrderTrackingView.as_view(), name="tracking"),
    path("api/<int:pk>/status/", order_status, name="status"),
]
