from django.urls import path

from .views import DashboardView, update_order_status

app_name = "dashboard"

urlpatterns = [
    path("", DashboardView.as_view(), name="index"),
    path("orders/<int:pk>/status/", update_order_status, name="update_status"),
]
