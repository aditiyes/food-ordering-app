from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from restaurants.models import MenuItem

from .cart import Cart
from .forms import CartQuantityForm


def cart_detail(request):
    return render(request, "cart/detail.html")


@require_POST
def cart_add(request, item_id):
    menu_item = get_object_or_404(
        MenuItem,
        pk=item_id,
        is_available=True,
        restaurant__is_active=True,
    )
    form = CartQuantityForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a quantity between 1 and 99.")
        return redirect("cart:detail")
    try:
        Cart(request).add(menu_item, form.cleaned_data["quantity"])
    except ValueError as error:
        messages.error(request, str(error))
        return redirect("cart:detail")

    messages.success(request, f"{menu_item.name} added to your cart.")
    return redirect("cart:detail")


@require_POST
def cart_update(request, item_id):
    form = CartQuantityForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a quantity between 1 and 99.")
        return redirect("cart:detail")
    try:
        Cart(request).update(item_id, form.cleaned_data["quantity"])
    except KeyError:
        messages.error(request, "That menu item is no longer in your cart.")
    except ValueError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Cart quantity updated.")
    return redirect("cart:detail")


@require_POST
def cart_remove(request, item_id):
    Cart(request).remove(item_id)
    messages.success(request, "Item removed from your cart.")
    return redirect("cart:detail")


@require_POST
def cart_clear(request):
    Cart(request).clear()
    messages.success(request, "Your cart has been cleared.")
    return redirect("cart:detail")
