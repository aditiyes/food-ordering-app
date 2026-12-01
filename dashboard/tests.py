from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from orders.models import Order, OrderItem
from restaurants.models import Restaurant


class DashboardTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="dashboard_admin",
            password="A-safe-test-password-593!",
            role=User.Role.ADMIN,
        )
        self.customer = User.objects.create_user(
            username="dashboard_customer",
            password="A-safe-test-password-593!",
        )
        self.restaurant = Restaurant.objects.create(
            name="Dashboard Kitchen",
            slug="dashboard-kitchen",
            address="123 Sample Street",
        )
        self.placed_order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            status=Order.Status.PLACED,
            subtotal=Decimal("30.00"),
            delivery_fee=Decimal("40.00"),
            tax=Decimal("1.50"),
            total=Decimal("71.50"),
            delivery_address="42 Example Street",
        )
        self.delivered_order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            status=Order.Status.DELIVERED,
            subtotal=Decimal("20.00"),
            delivery_fee=Decimal("40.00"),
            tax=Decimal("1.00"),
            total=Decimal("61.00"),
            delivery_address="42 Example Street",
        )
        self.cancelled_order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            status=Order.Status.CANCELLED,
            total=Decimal("999.00"),
            delivery_address="42 Example Street",
        )
        OrderItem.objects.create(
            order=self.placed_order,
            item_name="Masala Dosa",
            unit_price=Decimal("10.00"),
            quantity=3,
        )
        OrderItem.objects.create(
            order=self.delivered_order,
            item_name="Masala Dosa",
            unit_price=Decimal("10.00"),
            quantity=2,
        )
        OrderItem.objects.create(
            order=self.cancelled_order,
            item_name="Cancelled Dish",
            unit_price=Decimal("50.00"),
            quantity=10,
        )

    def test_dashboard_requires_admin_role(self):
        url = reverse("dashboard:index")
        self.assertEqual(self.client.get(url).status_code, 302)

        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_dashboard_aggregates_revenue_and_top_selling_items(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("dashboard:index"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["today_revenue"], Decimal("132.50"))
        self.assertEqual(response.context["today_order_count"], 2)
        self.assertEqual(response.context["incoming_order_count"], 1)
        self.assertEqual(len(response.context["incoming_orders"]), 1)
        top_item = response.context["top_selling_items"][0]
        self.assertEqual(top_item["item_name"], "Masala Dosa")
        self.assertEqual(top_item["units_sold"], 5)
        self.assertEqual(top_item["revenue"], Decimal("50.00"))
        self.assertNotContains(response, "Cancelled Dish")

    def test_admin_can_advance_order_status_and_cancel(self):
        self.client.force_login(self.admin)
        url = reverse(
            "dashboard:update_status",
            kwargs={"pk": self.placed_order.pk},
        )

        response = self.client.post(url, {"status": Order.Status.CONFIRMED})

        self.assertEqual(response.status_code, 302)
        self.placed_order.refresh_from_db()
        self.assertEqual(self.placed_order.status, Order.Status.CONFIRMED)

        response = self.client.post(url, {"status": Order.Status.DELIVERED})
        self.assertEqual(response.status_code, 302)
        self.placed_order.refresh_from_db()
        self.assertEqual(self.placed_order.status, Order.Status.CONFIRMED)

        response = self.client.post(url, {"status": Order.Status.PREPARING})
        self.assertEqual(response.status_code, 302)
        self.placed_order.refresh_from_db()
        self.assertEqual(self.placed_order.status, Order.Status.PREPARING)

        response = self.client.post(url, {"status": Order.Status.CANCELLED})
        self.assertEqual(response.status_code, 302)
        self.placed_order.refresh_from_db()
        self.assertEqual(self.placed_order.status, Order.Status.CANCELLED)
