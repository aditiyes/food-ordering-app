from decimal import Decimal

from django.core.management.base import BaseCommand

from restaurants.models import MenuItem, Restaurant


SAMPLE_RESTAURANTS = (
    {
        "name": "The Spice Route",
        "slug": "the-spice-route",
        "description": "Comforting Indian classics made fresh to order.",
        "address": "12 Market Street",
        "phone": "+91 98765 43210",
        "email": "hello@spiceroute.example.com",
        "opening_hours": "10:00 AM - 10:00 PM",
        "items": (
            ("Paneer Tikka", "paneer-tikka", "Starters", "Char-grilled paneer with house spices.", "220.00", True),
            ("Chicken Dum Biryani", "chicken-dum-biryani", "Main Course", "Slow-cooked basmati rice with fragrant spices.", "320.00", False),
            ("Masala Dosa", "masala-dosa", "South Indian", "Crisp rice crepe filled with seasoned potatoes.", "180.00", True),
            ("Mango Lassi", "mango-lassi", "Beverages", "Chilled yogurt drink blended with mango.", "110.00", True),
        ),
    },
    {
        "name": "Pasta & Co.",
        "slug": "pasta-and-co",
        "description": "Fresh pasta, slow-simmered sauces, and oven-baked favorites.",
        "address": "8 Garden Avenue",
        "phone": "+91 98765 12345",
        "email": "ciao@pastaco.example.com",
        "opening_hours": "11:00 AM - 11:00 PM",
        "items": (
            ("Classic Margherita Pizza", "classic-margherita-pizza", "Pizza", "Tomato, basil, and mozzarella.", "280.00", True),
            ("Creamy Alfredo Pasta", "creamy-alfredo-pasta", "Pasta", "Penne in a creamy parmesan sauce.", "310.00", True),
            ("Chicken Pesto Pasta", "chicken-pesto-pasta", "Pasta", "Grilled chicken with basil pesto.", "360.00", False),
            ("Tiramisu", "tiramisu", "Dessert", "Coffee-soaked sponge with mascarpone cream.", "190.00", True),
        ),
    },
    {
        "name": "Green Bowl Kitchen",
        "slug": "green-bowl-kitchen",
        "description": "Bright, balanced bowls and fresh ingredients every day.",
        "address": "45 Riverside Road",
        "phone": "+91 99887 66554",
        "email": "hello@greenbowl.example.com",
        "opening_hours": "9:00 AM - 9:00 PM",
        "items": (
            ("Rainbow Veggie Bowl", "rainbow-veggie-bowl", "Bowls", "Seasonal vegetables with lemon tahini.", "260.00", True),
            ("Grilled Chicken Bowl", "grilled-chicken-bowl", "Bowls", "Grilled chicken, grains, and greens.", "340.00", False),
            ("Avocado Toast", "avocado-toast", "Breakfast", "Sourdough topped with smashed avocado.", "230.00", True),
            ("Berry Smoothie", "berry-smoothie", "Beverages", "Mixed berries blended with yogurt.", "170.00", True),
        ),
    },
)


class Command(BaseCommand):
    help = "Create or update sample restaurants and menu items."

    def handle(self, *args, **options):
        restaurants_created = 0
        items_created = 0

        for restaurant_data in SAMPLE_RESTAURANTS:
            data = restaurant_data.copy()
            items = data.pop("items")
            data["is_active"] = True
            restaurant, created = Restaurant.objects.update_or_create(
                slug=data["slug"],
                defaults=data,
            )
            restaurants_created += int(created)

            for name, slug, category, description, price, is_vegetarian in items:
                _, created = MenuItem.objects.update_or_create(
                    restaurant=restaurant,
                    slug=slug,
                    defaults={
                        "name": name,
                        "category": category,
                        "description": description,
                        "price": Decimal(price),
                        "is_vegetarian": is_vegetarian,
                        "is_available": True,
                    },
                )
                items_created += int(created)

        self.stdout.write(
            self.style.SUCCESS(
                "Sample data ready: "
                f"{Restaurant.objects.count()} restaurants and "
                f"{MenuItem.objects.count()} menu items "
                f"({restaurants_created} restaurants and {items_created} items created)."
            )
        )
