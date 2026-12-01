from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase
from django.urls import reverse

from restaurants.models import MenuItem, Restaurant

from .cart import Cart, SESSION_KEY


class CartTests(TestCase):
    def setUp(self):
        self.session = self.client.session
        self.restaurant = Restaurant.objects.create(
            name="Cart Kitchen",
            slug="cart-kitchen",
            address="123 Sample Street",
        )
        self.item = MenuItem.objects.create(
            restaurant=self.restaurant,
            name="Sample Bowl",
            slug="sample-bowl",
            category="Bowls",
            price=Decimal("10.00"),
            is_vegetarian=True,
            is_available=True,
        )

    def cart_for_session(self):
        return Cart(SimpleNamespace(session=self.session))

    def cart_from_client(self):
        return Cart(SimpleNamespace(session=self.client.session))

    def test_cart_stores_only_ids_and_quantities_and_uses_current_database_price(self):
        cart = self.cart_for_session()
        cart.add(self.item, 3)
        self.item.price = Decimal("12.00")
        self.item.save(update_fields=["price"])

        updated_cart = self.cart_for_session()
        line = updated_cart.lines[0]
        self.assertEqual(updated_cart.session[SESSION_KEY], {str(self.item.pk): 3})
        self.assertEqual(line.menu_item.price, Decimal("12.00"))
        self.assertEqual(line.line_total, Decimal("36.00"))

    def test_cart_calculates_subtotal_delivery_tax_and_total(self):
        cart = self.cart_for_session()
        cart.add(self.item, 3)

        self.assertEqual(cart.subtotal, Decimal("30.00"))
        self.assertEqual(cart.delivery_fee, Decimal("40.00"))
        self.assertEqual(cart.tax, Decimal("1.50"))
        self.assertEqual(cart.total, Decimal("71.50"))
        self.assertEqual(cart.item_count, 3)

    def test_cart_updates_removes_clears_and_rejects_excess_quantity(self):
        cart = self.cart_for_session()
        cart.add(self.item, 2)
        cart.add(self.item, 1)
        self.assertEqual(cart.item_count, 3)

        cart.update(self.item.pk, 4)
        self.assertEqual(self.cart_for_session().item_count, 4)
        with self.assertRaises(ValueError):
            cart.add(self.item, 99)

        cart.remove(self.item.pk)
        self.assertEqual(self.cart_for_session().item_count, 0)
        empty_cart = self.cart_for_session()
        self.assertEqual(empty_cart.delivery_fee, Decimal("0.00"))
        self.assertEqual(empty_cart.tax, Decimal("0.00"))
        self.assertEqual(empty_cart.total, Decimal("0.00"))

        empty_cart.add(self.item)
        empty_cart.clear()
        self.assertEqual(self.cart_for_session().session[SESSION_KEY], {})

    def test_unavailable_menu_items_are_removed_from_session(self):
        cart = self.cart_for_session()
        cart.add(self.item)
        self.item.is_available = False
        self.item.save(update_fields=["is_available"])

        refreshed_cart = self.cart_for_session()
        self.assertEqual(refreshed_cart.lines, [])
        self.assertEqual(refreshed_cart.session[SESSION_KEY], {})

    def test_cart_mutations_require_post(self):
        self.assertEqual(
            self.client.get(reverse("cart:add", args=[self.item.pk])).status_code,
            405,
        )
        self.assertEqual(self.client.get(reverse("cart:clear")).status_code, 405)

    def test_cart_rejects_items_from_a_second_restaurant(self):
        other_restaurant = Restaurant.objects.create(
            name="Other Kitchen",
            slug="other-kitchen",
            address="456 Sample Street",
        )
        other_item = MenuItem.objects.create(
            restaurant=other_restaurant,
            name="Other Bowl",
            slug="other-bowl",
            price=Decimal("9.00"),
        )
        cart = self.cart_for_session()
        cart.add(self.item)

        with self.assertRaisesMessage(ValueError, "one restaurant at a time"):
            cart.add(other_item)

    def test_add_and_update_views_validate_quantities(self):
        response = self.client.post(
            reverse("cart:add", args=[self.item.pk]),
            {"quantity": "100"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.cart_from_client().item_count, 0)

        self.client.post(
            reverse("cart:add", args=[self.item.pk]),
            {"quantity": "2"},
        )
        response = self.client.post(
            reverse("cart:update", args=[self.item.pk]),
            {"quantity": "4"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.cart_from_client().item_count, 4)
