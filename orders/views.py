import logging

import razorpay
import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.generic import DetailView, FormView
from django.views.generic import ListView

from cart.cart import Cart

from .forms import CheckoutForm
from .models import Order
from .tracking import get_tracking_steps
from .services import (
    CartUnavailableError,
    EmptyCartError,
    PaymentConfigurationError,
    RazorpayOrderCreationError,
    create_order_from_cart,
)

logger = logging.getLogger(__name__)


class CheckoutView(LoginRequiredMixin, FormView):
    template_name = "orders/checkout.html"
    form_class = CheckoutForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not Cart(request).lines:
            messages.warning(request, "Add available items before checking out.")
            return redirect("cart:detail")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            order = create_order_from_cart(
                self.request.user,
                Cart(self.request),
                form.cleaned_data["delivery_address"],
            )
        except EmptyCartError:
            messages.warning(self.request, "Your cart is empty.")
            return redirect("cart:detail")
        except CartUnavailableError as error:
            messages.error(self.request, str(error))
            return redirect("cart:detail")
        except ValueError as error:
            messages.error(self.request, str(error))
            return self.form_invalid(form)
        except PaymentConfigurationError:
            logger.exception("Razorpay order creation is not configured.")
            messages.error(
                self.request,
                "Online payments are not configured yet. Please try again later.",
            )
            return redirect("cart:detail")
        except RazorpayOrderCreationError:
            logger.exception("Razorpay did not return an order ID.")
            messages.error(
                self.request,
                "The payment provider could not start checkout. Please try again.",
            )
            return redirect("cart:detail")
        except (
            razorpay.errors.BadRequestError,
            razorpay.errors.GatewayError,
            razorpay.errors.ServerError,
            requests.RequestException,
        ):
            logger.exception("Razorpay order creation failed.")
            messages.error(
                self.request,
                "The payment provider could not start checkout. Please try again.",
            )
            return redirect("cart:detail")
        return redirect("orders:payment", pk=order.pk)


class OrderPaymentView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = "orders/payment.html"
    context_object_name = "order"

    def get_queryset(self):
        return Order.objects.filter(
            user=self.request.user,
            status=Order.Status.PENDING,
        ).select_related("restaurant").prefetch_related("items")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["payment_config"] = {
            "keyId": settings.RAZORPAY_KEY_ID,
            "amountPaise": int(self.object.total * 100),
            "orderId": self.object.pk,
            "razorpayOrderId": self.object.razorpay_order_id,
        }
        return context


class OrderHistoryView(LoginRequiredMixin, ListView):
    model = Order
    template_name = "orders/history.html"
    context_object_name = "orders"
    paginate_by = 10

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .select_related("restaurant")
            .order_by("-created_at")
        )


class OrderTrackingView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = "orders/tracking.html"
    context_object_name = "order"

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .select_related("restaurant")
            .prefetch_related("items")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tracking_steps"] = get_tracking_steps(self.object.status)
        context["updated_at_local"] = timezone.localtime(self.object.updated_at)
        return context


@require_GET
def order_status(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    order = get_object_or_404(
        Order.objects.filter(user=request.user),
        pk=pk,
    )
    return JsonResponse(
        {
            "order_id": order.pk,
            "status": order.status,
            "status_display": order.get_status_display(),
            "updated_at": timezone.localtime(order.updated_at).isoformat(),
            "tracking_steps": get_tracking_steps(order.status),
        }
    )
