from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from functools import cached_property

from restaurants.models import MenuItem


SESSION_KEY = "food_ordering_cart"
MAX_QUANTITY = 99
DELIVERY_FEE = Decimal("40.00")
TAX_RATE = Decimal("0.05")
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class CartLine:
    menu_item: MenuItem
    quantity: int

    @property
    def line_total(self):
        return self.menu_item.price * self.quantity


class Cart:
    def __init__(self, request):
        self.session = request.session
        raw_cart = self.session.get(SESSION_KEY, {})
        if not isinstance(raw_cart, dict):
            raise ValueError("Invalid cart data in session.")
        self._quantities = {}
        for item_id, quantity in raw_cart.items():
            try:
                normalized_id = str(int(item_id))
            except (TypeError, ValueError) as error:
                raise ValueError("Invalid menu item in cart session.") from error
            self._validate_quantity(quantity)
            self._quantities[normalized_id] = quantity

    @property
    def quantities(self):
        return self._quantities.copy()

    @staticmethod
    def _validate_quantity(quantity):
        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity < 1
            or quantity > MAX_QUANTITY
        ):
            raise ValueError(
                f"Quantity must be between 1 and {MAX_QUANTITY}."
            )

    def _save(self):
        self.session[SESSION_KEY] = self._quantities
        self.session.modified = True
        self.__dict__.pop("lines", None)

    def add(self, menu_item, quantity=1):
        item_id = getattr(menu_item, "pk", menu_item)
        try:
            item_id = str(int(item_id))
        except (TypeError, ValueError) as error:
            raise ValueError("A valid menu item is required.") from error
        self._validate_quantity(quantity)
        item = (
            MenuItem.objects.filter(
                pk=item_id,
                is_available=True,
                restaurant__is_active=True,
            )
            .only("restaurant_id")
            .first()
        )
        if item is None:
            raise ValueError("This menu item is no longer available.")
        if (
            MenuItem.objects.filter(
                pk__in=self._quantities,
                is_available=True,
                restaurant__is_active=True,
            )
            .exclude(restaurant_id=item.restaurant_id)
            .exists()
        ):
            raise ValueError("You can order from one restaurant at a time.")
        updated_quantity = self._quantities.get(item_id, 0) + quantity
        self._validate_quantity(updated_quantity)
        self._quantities[item_id] = updated_quantity
        self._save()

    def update(self, menu_item_id, quantity):
        self._validate_quantity(quantity)
        try:
            item_id = str(int(menu_item_id))
        except (TypeError, ValueError) as error:
            raise ValueError("A valid menu item is required.") from error
        if item_id not in self._quantities:
            raise KeyError("That menu item is not in the cart.")
        self._quantities[item_id] = quantity
        self._save()

    def remove(self, menu_item_id):
        try:
            item_id = str(int(menu_item_id))
        except (TypeError, ValueError) as error:
            raise ValueError("A valid menu item is required.") from error
        if item_id in self._quantities:
            del self._quantities[item_id]
            self._save()

    def clear(self):
        self._quantities = {}
        self._save()

    @cached_property
    def lines(self):
        if not self._quantities:
            return []
        items = MenuItem.objects.filter(
            pk__in=self._quantities,
            is_available=True,
            restaurant__is_active=True,
        ).select_related("restaurant")
        items_by_id = {str(item.pk): item for item in items}

        stale_ids = set(self._quantities) - set(items_by_id)
        if stale_ids:
            for item_id in stale_ids:
                del self._quantities[item_id]
            self._save()

        return [
            CartLine(menu_item=items_by_id[item_id], quantity=quantity)
            for item_id, quantity in self._quantities.items()
        ]

    @property
    def item_count(self):
        return sum(line.quantity for line in self.lines)

    @property
    def subtotal(self):
        return sum((line.line_total for line in self.lines), ZERO).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    @property
    def delivery_fee(self):
        return DELIVERY_FEE if self.subtotal else ZERO

    @property
    def tax(self):
        return (self.subtotal * TAX_RATE).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    @property
    def total(self):
        return self.subtotal + self.delivery_fee + self.tax

    def __len__(self):
        return self.item_count
