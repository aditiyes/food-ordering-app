from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("item_name", "unit_price", "quantity", "created_at")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "restaurant",
        "status",
        "total",
        "created_at",
    )
    list_filter = ("status", "restaurant", "created_at")
    search_fields = ("id", "user__username", "razorpay_order_id")
    readonly_fields = (
        "status",
        "user",
        "restaurant",
        "subtotal",
        "delivery_fee",
        "tax",
        "total",
        "razorpay_order_id",
        "razorpay_payment_id",
        "delivery_address",
        "created_at",
        "updated_at",
    )
    inlines = (OrderItemInline,)


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("item_name", "order", "unit_price", "quantity", "created_at")
    search_fields = ("item_name", "order__id")
    readonly_fields = ("created_at",)
