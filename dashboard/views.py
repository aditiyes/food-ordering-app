from django.contrib import messages
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView

from accounts.decorators import admin_required
from orders.models import Order, OrderItem
from orders.services import (
    OrderStatusTransitionError,
    available_order_transitions,
    transition_order_status,
)

from .forms import OrderStatusForm

REVENUE_STATUSES = (
    Order.Status.PLACED,
    Order.Status.CONFIRMED,
    Order.Status.PREPARING,
    Order.Status.OUT_FOR_DELIVERY,
    Order.Status.DELIVERED,
)


class AdminRequiredMixin:
    @method_decorator(admin_required)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)


class DashboardView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        incoming_orders = list(
            Order.objects.filter(
                status__in=(
                    Order.Status.PLACED,
                    Order.Status.CONFIRMED,
                    Order.Status.PREPARING,
                    Order.Status.OUT_FOR_DELIVERY,
                )
            )
            .select_related("user", "restaurant")
            .prefetch_related("items")
            .order_by("created_at")[:50]
        )
        for order in incoming_orders:
            order.available_status_transitions = available_order_transitions(
                order.status
            )

        todays_metrics = Order.objects.filter(
            created_at__date=today,
            status__in=REVENUE_STATUSES,
        ).aggregate(
            revenue=Sum("total"),
            order_count=Count("id"),
        )
        line_revenue = ExpressionWrapper(
            F("unit_price") * F("quantity"),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
        top_selling_items = (
            OrderItem.objects.filter(order__status__in=REVENUE_STATUSES)
            .values("item_name")
            .annotate(
                units_sold=Sum("quantity"),
                revenue=Sum(line_revenue),
            )
            .order_by("-units_sold", "item_name")[:10]
        )

        context.update(
            {
                "incoming_orders": incoming_orders,
                "incoming_order_count": Order.objects.filter(
                    status__in=(
                        Order.Status.PLACED,
                        Order.Status.CONFIRMED,
                        Order.Status.PREPARING,
                        Order.Status.OUT_FOR_DELIVERY,
                    )
                ).aggregate(total=Count("id"))["total"],
                "today_revenue": todays_metrics["revenue"] or 0,
                "today_order_count": todays_metrics["order_count"],
                "top_selling_items": top_selling_items,
                "dashboard_date": today,
            }
        )
        return context


@admin_required
@require_POST
def update_order_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    form = OrderStatusForm(request.POST, order=order)
    if not form.is_valid():
        messages.error(request, "Choose a valid next status for this order.")
        return redirect("dashboard:index")

    try:
        transition_order_status(pk, form.cleaned_data["status"])
    except OrderStatusTransitionError as error:
        messages.error(request, str(error))
        return redirect("dashboard:index")

    messages.success(request, f"Order #{pk} status updated.")
    return redirect("dashboard:index")
