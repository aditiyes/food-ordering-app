from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

import razorpay
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404

from cart.cart import DELIVERY_FEE, TAX_RATE, ZERO, Cart
from restaurants.models import MenuItem

from .models import Order, OrderItem


class PaymentConfigurationError(Exception):
    pass


class EmptyCartError(Exception):
    pass


class CartUnavailableError(Exception):
    pass


class PaymentStateError(Exception):
    pass


class RazorpayOrderCreationError(Exception):
    pass


class OrderStatusTransitionError(Exception):
    pass


STATUS_TRANSITIONS = {
    Order.Status.PLACED: (
        Order.Status.CONFIRMED,
        Order.Status.CANCELLED,
    ),
    Order.Status.CONFIRMED: (
        Order.Status.PREPARING,
        Order.Status.CANCELLED,
    ),
    Order.Status.PREPARING: (
        Order.Status.OUT_FOR_DELIVERY,
        Order.Status.CANCELLED,
    ),
    Order.Status.OUT_FOR_DELIVERY: (
        Order.Status.DELIVERED,
        Order.Status.CANCELLED,
    ),
}


def available_order_transitions(status):
    labels = dict(Order.Status.choices)
    return [
        (next_status, labels[next_status])
        for next_status in STATUS_TRANSITIONS.get(status, ())
    ]


def get_razorpay_client():
    key_id = settings.RAZORPAY_KEY_ID
    key_secret = settings.RAZORPAY_KEY_SECRET
    if not key_id.startswith("rzp_test_") or not key_secret:
        raise PaymentConfigurationError(
            "Razorpay test-mode credentials are not configured."
        )
    return razorpay.Client(auth=(key_id, key_secret))


@transaction.atomic
def transition_order_status(order_id: int, new_status: str):
    order = Order.objects.select_for_update().get(pk=order_id)
    allowed_statuses = STATUS_TRANSITIONS.get(order.status, ())
    if new_status not in allowed_statuses:
        raise OrderStatusTransitionError(
            f"Cannot move an order from {order.get_status_display()} to "
            f"{dict(Order.Status.choices).get(new_status, new_status)}."
        )

    order.status = new_status
    order.save(update_fields=["status", "updated_at"])
    return order


def calculate_order_totals(items_and_quantities: Iterable[tuple[MenuItem, int]]):
    subtotal = sum(
        (item.price * quantity for item, quantity in items_and_quantities),
        ZERO,
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    delivery_fee = DELIVERY_FEE if subtotal else ZERO
    tax = (subtotal * TAX_RATE).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )
    return {
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "tax": tax,
        "total": subtotal + delivery_fee + tax,
    }


@transaction.atomic
def create_order_from_cart(user, cart: Cart, delivery_address: str, client=None):
    quantities = cart.quantities
    if not quantities:
        raise EmptyCartError("Your cart is empty.")
    if not delivery_address.strip():
        raise ValueError("A delivery address is required.")

    items = list(
        MenuItem.objects.select_for_update()
        .filter(
            pk__in=quantities,
            is_available=True,
            restaurant__is_active=True,
        )
        .select_related("restaurant")
        .order_by("pk")
    )
    if len(items) != len(quantities):
        raise CartUnavailableError(
            "One or more cart items are no longer available. Review your cart."
        )

    restaurant_ids = {item.restaurant_id for item in items}
    if len(restaurant_ids) != 1:
        raise CartUnavailableError(
            "Your cart must contain items from one restaurant."
        )

    items_and_quantities = [
        (item, quantities[str(item.pk)])
        for item in items
    ]
    totals = calculate_order_totals(items_and_quantities)
    order = Order.objects.create(
        user=user,
        restaurant=items[0].restaurant,
        delivery_address=delivery_address.strip(),
        **totals,
    )
    OrderItem.objects.bulk_create(
        [
            OrderItem(
                order=order,
                menu_item=item,
                item_name=item.name,
                unit_price=item.price,
                quantity=quantity,
            )
            for item, quantity in items_and_quantities
        ]
    )

    razorpay_client = client or get_razorpay_client()
    razorpay_order = razorpay_client.order.create(
        data={
            "amount": int(order.total * 100),
            "currency": "INR",
            "receipt": f"foodapp_{order.pk}",
            "notes": {"foodapp_order_id": str(order.pk)},
        }
    )
    razorpay_order_id = razorpay_order.get("id")
    if not razorpay_order_id:
        raise RazorpayOrderCreationError("Razorpay did not return an order ID.")

    order.razorpay_order_id = razorpay_order_id
    order.save(update_fields=["razorpay_order_id", "updated_at"])
    return order


@transaction.atomic
def verify_payment_for_order(
    *,
    user,
    order_id: int,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    client=None,
):
    order = get_object_or_404(
        Order.objects.select_for_update(),
        pk=order_id,
        user=user,
    )
    if order.status != Order.Status.PENDING:
        raise PaymentStateError("This order is not awaiting payment.")

    if not razorpay_order_id or razorpay_order_id != order.razorpay_order_id:
        order.status = Order.Status.PAYMENT_FAILED
        order.save(update_fields=["status", "updated_at"])
        return False
    if not razorpay_payment_id or not razorpay_signature:
        order.status = Order.Status.PAYMENT_FAILED
        order.save(update_fields=["status", "updated_at"])
        return False

    razorpay_client = client or get_razorpay_client()
    try:
        verified = razorpay_client.utility.verify_payment_signature(
            {
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": razorpay_signature,
            }
        )
    except razorpay.errors.SignatureVerificationError:
        order.status = Order.Status.PAYMENT_FAILED
        order.save(update_fields=["status", "updated_at"])
        return False

    if verified is False:
        order.status = Order.Status.PAYMENT_FAILED
        order.save(update_fields=["status", "updated_at"])
        return False

    order.status = Order.Status.PLACED
    order.razorpay_payment_id = razorpay_payment_id
    order.save(
        update_fields=[
            "status",
            "razorpay_payment_id",
            "updated_at",
        ]
    )
    return True
