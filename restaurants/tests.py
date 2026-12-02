from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import MenuItem, Restaurant


class RestaurantCatalogTests(TestCase):
    def create_restaurant(self, name, slug, is_active=True):
        return Restaurant.objects.create(
            name=name,
            slug=slug,
            address="123 Sample Street",
            is_active=is_active,
        )

    def create_item(self, restaurant, name, slug, category, vegetarian=True):
        return MenuItem.objects.create(
            restaurant=restaurant,
            name=name,
            slug=slug,
            category=category,
            description="Freshly prepared",
            price="12.50",
            is_vegetarian=vegetarian,
            is_available=True,
        )

    def test_listing_filters_by_category_and_food_type_on_same_menu_item(self):
        restaurant = self.create_restaurant("Mixed Menu", "mixed-menu")
        self.create_item(restaurant, "Veg pizza", "veg-pizza", "Pizza", True)
        self.create_item(restaurant, "Chicken wings", "chicken-wings", "Sides", False)
        matching = self.create_restaurant("Meat Pizza", "meat-pizza")
        self.create_item(matching, "Chicken pizza", "chicken-pizza", "Pizza", False)
        self.create_restaurant("Hidden", "hidden", is_active=False)

        response = self.client.get(
            reverse("restaurants:list"),
            {"category": "Pizza", "food_type": "non_veg"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [restaurant.name for restaurant in response.context["restaurants"]],
            ["Meat Pizza"],
        )

    def test_listing_searches_restaurants_and_dishes_and_paginates(self):
        for index in range(10):
            restaurant = self.create_restaurant(
                f"Sample {index:02}",
                f"sample-{index:02}",
            )
            self.create_item(
                restaurant,
                f"Dish {index:02}",
                f"dish-{index:02}",
                "Lunch",
            )

        first_page = self.client.get(reverse("restaurants:list"), {"q": "Dish"})
        second_page = self.client.get(
            reverse("restaurants:list"),
            {"q": "Dish", "page": 2},
        )

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(len(first_page.context["restaurants"]), 9)
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(len(second_page.context["restaurants"]), 1)

    def test_listing_filters_by_cuisine_and_preserves_restaurant_coordinates(self):
        nearby = Restaurant.objects.create(
            name="Pune Kitchen",
            slug="pune-kitchen",
            cuisine="Maharashtrian",
            address="Deccan, Pune",
            latitude="18.520400",
            longitude="73.856700",
        )
        other = self.create_restaurant("Pasta Place", "pasta-place")
        other.cuisine = "Italian"
        other.save(update_fields=["cuisine"])
        self.create_item(nearby, "Misal Pav", "misal-pav", "Street Food")
        self.create_item(other, "Pasta", "pasta", "Pasta")
        nearby.refresh_from_db()

        response = self.client.get(
            reverse("restaurants:list"),
            {"cuisine": "maharashtrian"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["restaurants"]), [nearby])
        self.assertEqual(response.context["restaurants"][0].latitude, nearby.latitude)

    def test_restaurant_detail_filters_available_menu_items(self):
        restaurant = self.create_restaurant("Details", "details")
        available = self.create_item(
            restaurant,
            "Veg pasta",
            "veg-pasta",
            "Pasta",
            True,
        )
        unavailable = MenuItem.objects.create(
            restaurant=restaurant,
            name="Unavailable pasta",
            slug="unavailable-pasta",
            category="Pasta",
            price="10.00",
            is_vegetarian=True,
            is_available=False,
        )

        response = self.client.get(
            reverse("restaurants:detail", args=[restaurant.slug]),
            {"category": "Pasta", "food_type": "veg"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["menu_items"]), [available])
        self.assertNotContains(response, unavailable.name)

    def test_management_views_require_admin_role(self):
        management_url = reverse("restaurants:manage_restaurants")
        self.assertEqual(self.client.get(management_url).status_code, 302)

        customer = User.objects.create_user(
            username="catalog_customer",
            password="A-safe-test-password-593!",
        )
        self.client.force_login(customer)
        self.assertEqual(self.client.get(management_url).status_code, 302)

    def test_admin_can_create_restaurant_and_menu_item(self):
        admin = User.objects.create_user(
            username="catalog_admin",
            password="A-safe-test-password-593!",
            role=User.Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("restaurants:restaurant_create"),
            {
                "name": "New Restaurant",
                "slug": "",
                "description": "A new local kitchen",
                "address": "456 Main Road",
                "phone": "123456789",
                "email": "new@example.com",
                "opening_hours": "10:00-22:00",
                "is_active": "on",
            },
        )

        restaurant = Restaurant.objects.get(name="New Restaurant")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(restaurant.slug, "new-restaurant")

        response = self.client.post(
            reverse("restaurants:menu_item_create"),
            {
                "restaurant": restaurant.pk,
                "name": "New Dish",
                "slug": "",
                "category": "Lunch",
                "description": "A new menu item",
                "price": "15.50",
                "is_vegetarian": "on",
                "is_available": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            MenuItem.objects.filter(
                restaurant=restaurant,
                slug="new-dish",
                price="15.50",
            ).exists()
        )

    def test_seed_command_is_idempotent(self):
        call_command("seed_food_data")
        call_command("seed_food_data")

        self.assertEqual(Restaurant.objects.count(), 9)
        self.assertEqual(MenuItem.objects.count(), 45)
        self.assertTrue(
            Restaurant.objects.filter(
                cuisine="Maharashtrian",
                latitude__isnull=False,
                longitude__isnull=False,
            ).exists()
        )

    def test_seed_command_if_empty_preserves_existing_catalog(self):
        existing = self.create_restaurant("My Restaurant", "my-restaurant")

        call_command("seed_food_data", if_empty=True)

        self.assertEqual(list(Restaurant.objects.all()), [existing])
        self.assertEqual(MenuItem.objects.count(), 0)
