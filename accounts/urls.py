from django.urls import path

from .views import (
    FoodLoginView,
    FoodLogoutView,
    ProfileView,
    RegisterView,
)

app_name = "accounts"

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", FoodLoginView.as_view(), name="login"),
    path("logout/", FoodLogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
]
