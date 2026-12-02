from django.contrib import admin

from .models import MenuItem, Restaurant


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ("name", "cuisine", "address", "is_active", "created_at")
    list_filter = ("cuisine", "is_active")
    search_fields = ("name", "cuisine", "address")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("created_at", "updated_at")


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "restaurant",
        "category",
        "price",
        "is_vegetarian",
        "is_available",
    )
    list_filter = ("restaurant", "category", "is_vegetarian", "is_available")
    search_fields = ("name", "description", "restaurant__name")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("created_at", "updated_at")
