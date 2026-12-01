from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import razorpay
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import User
from cart.cart import SESSION_KEY
from orders.models import Order
from orders.services import create_order_from_cart
from restaurants.models import MenuItem, Restaurant


class PaymentVerificationViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="payment_customer",
            password="A-safe-test-password-593!",
        )
        self.restaurant = Restaurant.objects.create(
            name="Payment Kitchen",
            slug="payment-kitchen",
            address="123 Sample Street",
        )
        self.item = MenuItem.objects.create(
            restaurant=self.restaurant,
            name="Payment Bowl",
            slug="payment-bowl",
            price=Decimal("10.00"),
            is_vegetarian=True,
            is_available=True,
        )
        self.gateway = Mock()
        self.gateway.order.create.return_value = {"id": "order_test_100"}
        self.order = create_order_from_cart(
            self.user,
            SimpleNamespace(quantities={str(self.item.pk): 1}),
            "42 Example Street",
            client=self.gateway,
        )
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        session = self.client.session
        session[SESSION_KEY] = {str(self.item.pk): 1}
        session.save()

    def payment_page(self):
        return self.client.get(
            reverse("orders:payment", kwargs={"pk": self.order.pk})
        )

    def test_verify_endpoint_requires_csrf_token(self):
        self.payment_page()

        response = self.client.post(
            reverse("payments:verify"),
            {
                "order_id": self.order.pk,
                "razorpay_order_id": self.order.razorpay_order_id,
                "razorpay_payment_id": "pay_test_101",
                "razorpay_signature": "valid",
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_verified_payment_clears_cart(self):
        self.gateway.utility.verify_payment_signature.return_value = True
        response = self.payment_page()
        csrf_token = response.cookies["csrftoken"].value

        with patch(
            "orders.services.get_razorpay_client",
            return_value=self.gateway,
        ):
            response = self.client.post(
                reverse("payments:verify"),
                {
                    "csrfmiddlewaretoken": csrf_token,
                    "order_id": self.order.pk,
                    "razorpay_order_id": self.order.razorpay_order_id,
                    "razorpay_payment_id": "pay_test_101",
                    "razorpay_signature": "valid",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse("orders:tracking", kwargs={"pk": self.order.pk}),
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PLACED)
        self.assertEqual(self.client.session.get(SESSION_KEY), {})

    def test_failed_payment_keeps_cart_and_marks_order_failed(self):
        self.gateway.utility.verify_payment_signature.side_effect = (
            razorpay.errors.SignatureVerificationError("Invalid signature")
        )
        response = self.payment_page()
        csrf_token = response.cookies["csrftoken"].value

        with patch(
            "orders.services.get_razorpay_client",
            return_value=self.gateway,
        ):
            response = self.client.post(
                reverse("payments:verify"),
                {
                    "csrfmiddlewaretoken": csrf_token,
                    "order_id": self.order.pk,
                    "razorpay_order_id": self.order.razorpay_order_id,
                    "razorpay_payment_id": "pay_test_101",
                    "razorpay_signature": "invalid",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAYMENT_FAILED)
        self.assertEqual(self.client.session[SESSION_KEY], {str(self.item.pk): 1})
