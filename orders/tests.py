from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import razorpay
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from cart.cart import SESSION_KEY, Cart
from restaurants.models import MenuItem, Restaurant

from .models import Order, OrderItem
from .services import (
    CartUnavailableError,
    EmptyCartError,
    PaymentStateError,
    create_order_from_cart,
    verify_payment_for_order,
)
from .tracking import get_tracking_steps


class OrderPaymentServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="paying_customer",
            password="A-safe-test-password-593!",
        )
        self.restaurant = Restaurant.objects.create(
            name="Order Kitchen",
            slug="order-kitchen",
            address="123 Sample Street",
        )
        self.item = MenuItem.objects.create(
            restaurant=self.restaurant,
            name="Bowl of Rice",
            slug="bowl-of-rice",
            price=Decimal("10.00"),
            is_vegetarian=True,
            is_available=True,
        )
        self.gateway = Mock()
        self.gateway.order.create.return_value = {"id": "order_test_123"}

    def cart_with(self, quantities=None):
        return Cart(
            SimpleNamespace(
                session={
                    SESSION_KEY: quantities
                    if quantities is not None
                    else {str(self.item.pk): 2}
                }
            )
        )

    def create_order(self, cart=None):
        return create_order_from_cart(
            self.user,
            cart if cart is not None else self.cart_with(),
            "42 Example Street",
            client=self.gateway,
        )

    def test_order_uses_database_prices_and_snapshots_items(self):
        self.item.price = Decimal("12.00")
        self.item.save(update_fields=["price"])

        order = self.create_order()

        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.subtotal, Decimal("24.00"))
        self.assertEqual(order.delivery_fee, Decimal("40.00"))
        self.assertEqual(order.tax, Decimal("1.20"))
        self.assertEqual(order.total, Decimal("65.20"))
        self.assertEqual(order.delivery_address, "42 Example Street")
        self.assertEqual(order.razorpay_order_id, "order_test_123")
        order_item = order.items.get()
        self.assertEqual(order_item.item_name, "Bowl of Rice")
        self.assertEqual(order_item.unit_price, Decimal("12.00"))
        self.assertEqual(order_item.quantity, 2)
        self.gateway.order.create.assert_called_once_with(
            data={
                "amount": 6520,
                "currency": "INR",
                "receipt": f"foodapp_{order.pk}",
                "notes": {"foodapp_order_id": str(order.pk)},
            }
        )

    def test_order_creation_rolls_back_when_razorpay_fails(self):
        self.gateway.order.create.side_effect = razorpay.errors.ServerError(
            "Test gateway failure"
        )

        with self.assertRaises(razorpay.errors.ServerError):
            self.create_order()

        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_order_creation_rejects_empty_or_unavailable_carts(self):
        with self.assertRaisesMessage(EmptyCartError, "Your cart is empty"):
            self.create_order(self.cart_with({}))

        self.item.is_available = False
        self.item.save(update_fields=["is_available"])
        with self.assertRaises(CartUnavailableError):
            self.create_order()

        self.assertEqual(Order.objects.count(), 0)

    def test_order_creation_rejects_mixed_restaurants(self):
        second_restaurant = Restaurant.objects.create(
            name="Second Kitchen",
            slug="second-kitchen",
            address="456 Example Street",
        )
        second_item = MenuItem.objects.create(
            restaurant=second_restaurant,
            name="Salad",
            slug="salad",
            price=Decimal("8.00"),
        )
        cart = self.cart_with(
            {
                str(self.item.pk): 1,
                str(second_item.pk): 1,
            }
        )

        with self.assertRaises(CartUnavailableError):
            self.create_order(cart)

        self.assertEqual(Order.objects.count(), 0)

    def test_valid_signature_places_order_and_records_payment_id(self):
        order = self.create_order()
        payment_gateway = Mock()
        payment_gateway.utility.verify_payment_signature.return_value = True

        verified = verify_payment_for_order(
            user=self.user,
            order_id=order.pk,
            razorpay_order_id="order_test_123",
            razorpay_payment_id="pay_test_456",
            razorpay_signature="valid_signature",
            client=payment_gateway,
        )

        self.assertTrue(verified)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PLACED)
        self.assertEqual(order.razorpay_payment_id, "pay_test_456")
        payment_gateway.utility.verify_payment_signature.assert_called_once_with(
            {
                "razorpay_order_id": "order_test_123",
                "razorpay_payment_id": "pay_test_456",
                "razorpay_signature": "valid_signature",
            }
        )

    def test_invalid_signature_marks_order_failed(self):
        order = self.create_order()
        payment_gateway = Mock()
        payment_gateway.utility.verify_payment_signature.side_effect = (
            razorpay.errors.SignatureVerificationError("Invalid signature")
        )

        verified = verify_payment_for_order(
            user=self.user,
            order_id=order.pk,
            razorpay_order_id="order_test_123",
            razorpay_payment_id="pay_test_456",
            razorpay_signature="invalid_signature",
            client=payment_gateway,
        )

        self.assertFalse(verified)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAYMENT_FAILED)
        self.assertFalse(order.razorpay_payment_id)

    def test_wrong_gateway_order_id_fails_without_calling_signature_client(self):
        order = self.create_order()
        payment_gateway = Mock()

        verified = verify_payment_for_order(
            user=self.user,
            order_id=order.pk,
            razorpay_order_id="another_order",
            razorpay_payment_id="pay_test_456",
            razorpay_signature="invalid_signature",
            client=payment_gateway,
        )

        self.assertFalse(verified)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAYMENT_FAILED)
        payment_gateway.utility.verify_payment_signature.assert_not_called()

    def test_placed_order_cannot_be_verified_twice(self):
        order = self.create_order()
        verify_payment_for_order(
            user=self.user,
            order_id=order.pk,
            razorpay_order_id="order_test_123",
            razorpay_payment_id="pay_test_456",
            razorpay_signature="valid_signature",
            client=self.gateway,
        )
        with self.assertRaises(PaymentStateError):
            verify_payment_for_order(
                user=self.user,
                order_id=order.pk,
                razorpay_order_id="order_test_123",
                razorpay_payment_id="pay_test_456",
                razorpay_signature="valid_signature",
                client=self.gateway,
            )


class OrderTrackingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="tracking_customer",
            password="A-safe-test-password-593!",
        )
        self.other_user = User.objects.create_user(
            username="other_tracking_customer",
            password="A-safe-test-password-593!",
        )
        self.restaurant = Restaurant.objects.create(
            name="Tracking Kitchen",
            slug="tracking-kitchen",
            address="123 Sample Street",
        )
        self.order = Order.objects.create(
            user=self.user,
            restaurant=self.restaurant,
            status=Order.Status.PLACED,
            subtotal=Decimal("10.00"),
            delivery_fee=Decimal("40.00"),
            tax=Decimal("0.50"),
            total=Decimal("50.50"),
            delivery_address="42 Example Street",
        )

    def test_history_contains_only_the_authenticated_customers_orders(self):
        Order.objects.create(
            user=self.other_user,
            restaurant=self.restaurant,
            status=Order.Status.PLACED,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("orders:history"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["orders"]), [self.order])

    def test_tracking_page_is_customer_scoped_and_contains_progress(self):
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("orders:tracking", kwargs={"pk": self.order.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Order placed")
        self.assertContains(response, "Confirmed")
        self.assertContains(response, "42 Example Street")
        self.assertContains(response, "refreshOrderStatus")

        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse("orders:tracking", kwargs={"pk": self.order.pk})
        )
        self.assertEqual(response.status_code, 404)

    def test_json_endpoint_returns_current_status_and_progress(self):
        self.client.force_login(self.user)
        url = reverse("orders:status", kwargs={"pk": self.order.pk})

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], Order.Status.PLACED)
        self.assertTrue(response.json()["tracking_steps"][0]["current"])

        self.order.status = Order.Status.PREPARING
        self.order.save(update_fields=["status", "updated_at"])
        response = self.client.get(url)
        self.assertEqual(response.json()["status"], Order.Status.PREPARING)
        self.assertTrue(response.json()["tracking_steps"][2]["current"])

    def test_json_endpoint_requires_authentication_and_customer_ownership(self):
        url = reverse("orders:status", kwargs={"pk": self.order.pk})
        self.assertEqual(self.client.get(url).status_code, 401)

        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_cancelled_status_has_no_active_progress_step(self):
        steps = get_tracking_steps(Order.Status.CANCELLED)
        self.assertFalse(any(step["current"] for step in steps))
        self.assertFalse(any(step["complete"] for step in steps))


class OrderCheckoutViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="checkout_customer",
            password="A-safe-test-password-593!",
        )
        self.restaurant = Restaurant.objects.create(
            name="Checkout Kitchen",
            slug="checkout-kitchen",
            address="123 Sample Street",
        )
        self.item = MenuItem.objects.create(
            restaurant=self.restaurant,
            name="Checkout Bowl",
            slug="checkout-bowl",
            price=Decimal("10.00"),
            is_vegetarian=True,
            is_available=True,
        )
        self.gateway = Mock()
        self.gateway.order.create.return_value = {"id": "order_checkout_123"}

    def create_order(self):
        return create_order_from_cart(
            self.user,
            Cart(
                SimpleNamespace(
                    session={SESSION_KEY: {str(self.item.pk): 2}}
                )
            ),
            "42 Example Street",
            client=self.gateway,
        )

    @override_settings(
        RAZORPAY_KEY_ID="rzp_test_public_key",
        RAZORPAY_KEY_SECRET="test-only-secret",
    )
    def test_checkout_creates_order_and_redirects_to_payment(self):
        order = self.create_order()
        self.client.force_login(self.user)
        session = self.client.session
        session[SESSION_KEY] = {str(self.item.pk): 2}
        session.save()

        with patch(
            "orders.views.create_order_from_cart",
            return_value=order,
        ) as create_order_mock:
            response = self.client.post(
                reverse("orders:checkout"),
                {"delivery_address": "42 Example Street"},
            )

        self.assertRedirects(
            response,
            reverse("orders:payment", kwargs={"pk": order.pk}),
            fetch_redirect_response=False,
        )
        self.assertEqual(create_order_mock.call_args.args[0], self.user)
        self.assertEqual(
            create_order_mock.call_args.args[2],
            "42 Example Street",
        )

    @override_settings(
        RAZORPAY_KEY_ID="rzp_test_public_key",
        RAZORPAY_KEY_SECRET="do-not-render-this-secret",
    )
    def test_payment_page_exposes_public_key_only(self):
        order = self.create_order()
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("orders:payment", kwargs={"pk": order.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["payment_config"]["keyId"],
            "rzp_test_public_key",
        )
        self.assertContains(response, "rzp_test_public_key")
        self.assertNotContains(response, "do-not-render-this-secret")
