from django.urls import path

from .views import payment_verify

app_name = "payments"

urlpatterns = [
    path("verify/", payment_verify, name="verify"),
]
