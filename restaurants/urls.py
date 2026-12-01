from django.urls import path

from .views import (
    MenuItemCreateView,
    MenuItemDeleteView,
    MenuItemManageListView,
    MenuItemUpdateView,
    RestaurantCreateView,
    RestaurantDeleteView,
    RestaurantDetailView,
    RestaurantListView,
    RestaurantManageListView,
    RestaurantUpdateView,
)

app_name = "restaurants"

urlpatterns = [
    path("", RestaurantListView.as_view(), name="list"),
    path("restaurants/<slug:slug>/", RestaurantDetailView.as_view(), name="detail"),
    path("manage/restaurants/", RestaurantManageListView.as_view(), name="manage_restaurants"),
    path("manage/restaurants/new/", RestaurantCreateView.as_view(), name="restaurant_create"),
    path("manage/restaurants/<int:pk>/edit/", RestaurantUpdateView.as_view(), name="restaurant_update"),
    path("manage/restaurants/<int:pk>/delete/", RestaurantDeleteView.as_view(), name="restaurant_delete"),
    path("manage/menu-items/", MenuItemManageListView.as_view(), name="manage_menu_items"),
    path("manage/menu-items/new/", MenuItemCreateView.as_view(), name="menu_item_create"),
    path("manage/menu-items/<int:pk>/edit/", MenuItemUpdateView.as_view(), name="menu_item_update"),
    path("manage/menu-items/<int:pk>/delete/", MenuItemDeleteView.as_view(), name="menu_item_delete"),
]
