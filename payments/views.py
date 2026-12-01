import logging

import razorpay
import requests
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from cart.cart import Cart
from orders.services import (
    PaymentConfigurationError,
    PaymentStateError,
    verify_payment_for_order,
)

logger = logging.getLogger(__name__)


@login_required
@require_POST
def payment_verify(request):
    try:
        order_id = int(request.POST.get("order_id", ""))
    except (TypeError, ValueError):
        messages.error(request, "The order could not be identified for verification.")
        return redirect("accounts:profile")
    if order_id < 1:
        messages.error(request, "The order could not be identified for verification.")
        return redirect("accounts:profile")

    try:
        verified = verify_payment_for_order(
            user=request.user,
            order_id=order_id,
            razorpay_order_id=request.POST.get("razorpay_order_id", ""),
            razorpay_payment_id=request.POST.get("razorpay_payment_id", ""),
            razorpay_signature=request.POST.get("razorpay_signature", ""),
        )
    except PaymentStateError as error:
        messages.error(request, str(error))
        return redirect("orders:tracking", pk=order_id)
    except PaymentConfigurationError:
        logger.exception("Razorpay payment verification is not configured.")
        messages.error(request, "Payment verification is unavailable right now.")
        return redirect("orders:tracking", pk=order_id)
    except (
        razorpay.errors.BadRequestError,
        razorpay.errors.GatewayError,
        razorpay.errors.ServerError,
        requests.RequestException,
    ):
        logger.exception("Razorpay payment verification failed.")
        messages.error(request, "Payment verification is unavailable right now.")
        return redirect("orders:tracking", pk=order_id)

    if verified:
        Cart(request).clear()
        messages.success(request, "Payment verified and your order has been placed.")
        return redirect("orders:tracking", pk=order_id)
    else:
        messages.error(request, "Payment could not be verified. Your cart is unchanged.")
        return redirect("orders:tracking", pk=order_id)
