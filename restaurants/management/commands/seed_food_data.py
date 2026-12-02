from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from restaurants.models import MenuItem, Restaurant


SAMPLE_RESTAURANTS = (
    {
        "name": "The Spice Route",
        "slug": "the-spice-route",
        "cuisine": "North Indian",
        "description": "Comforting North Indian classics, slow-cooked and made fresh to order.",
        "address": "Koregaon Park, Pune",
        "latitude": "18.5362",
        "longitude": "73.8958",
        "opening_hours": "10:00 AM - 10:00 PM",
        "items": (
            ("Paneer Tikka", "Starters", "Char-grilled paneer with house spices.", "220.00", True),
            ("Chicken Dum Biryani", "Biryani", "Fragrant basmati rice layered with slow-cooked chicken.", "320.00", False),
            ("Butter Chicken", "Main Course", "Tandoori chicken in a rich, silky tomato gravy.", "340.00", False),
            ("Dal Makhani", "Main Course", "Black lentils simmered overnight with a touch of cream.", "240.00", True),
            ("Mango Lassi", "Beverages", "Chilled yoghurt drink blended with sweet mango.", "110.00", True),
        ),
    },
    {
        "name": "Pasta & Co.",
        "slug": "pasta-and-co",
        "cuisine": "Italian",
        "description": "Fresh pasta, slow-simmered sauces, and oven-baked favourites.",
        "address": "Kalyani Nagar, Pune",
        "latitude": "18.5481",
        "longitude": "73.9048",
        "opening_hours": "11:00 AM - 11:00 PM",
        "items": (
            ("Classic Margherita Pizza", "Pizza", "Tomato, basil, and mozzarella on a crisp base.", "280.00", True),
            ("Creamy Alfredo Pasta", "Pasta", "Penne in a creamy parmesan sauce.", "310.00", True),
            ("Chicken Pesto Pasta", "Pasta", "Grilled chicken tossed in fresh basil pesto.", "360.00", False),
            ("Truffle Garlic Bread", "Sides", "Toasted sourdough with garlic butter and herbs.", "160.00", True),
            ("Tiramisu", "Dessert", "Coffee-soaked sponge layered with mascarpone cream.", "190.00", True),
        ),
    },
    {
        "name": "Green Bowl Kitchen",
        "slug": "green-bowl-kitchen",
        "cuisine": "Healthy bowls",
        "description": "Colourful, balanced bowls made with fresh ingredients every day.",
        "address": "Baner, Pune",
        "latitude": "18.5590",
        "longitude": "73.7868",
        "opening_hours": "9:00 AM - 9:00 PM",
        "items": (
            ("Rainbow Veggie Bowl", "Bowls", "Seasonal vegetables, quinoa, and lemon tahini.", "260.00", True),
            ("Grilled Chicken Bowl", "Bowls", "Herb-grilled chicken with brown rice and greens.", "340.00", False),
            ("Paneer Protein Bowl", "Bowls", "Tandoori paneer, chickpeas, and crunchy greens.", "295.00", True),
            ("Avocado Toast", "Breakfast", "Sourdough topped with smashed avocado and chilli.", "230.00", True),
            ("Berry Smoothie", "Beverages", "Mixed berries blended with yoghurt.", "170.00", True),
        ),
    },
    {
        "name": "Deccan Tiffin House",
        "slug": "deccan-tiffin-house",
        "cuisine": "South Indian",
        "description": "Crisp dosas, comforting tiffin plates, and freshly brewed filter coffee.",
        "address": "Deccan Gymkhana, Pune",
        "latitude": "18.5173",
        "longitude": "73.8412",
        "opening_hours": "7:00 AM - 10:00 PM",
        "items": (
            ("Mysore Masala Dosa", "South Indian", "Crisp dosa with spiced potato and house chutney.", "190.00", True),
            ("Idli Vada Sambar", "South Indian", "Steamed idlis and golden vada with hot sambar.", "150.00", True),
            ("Ghee Podi Uttapam", "South Indian", "Soft rice pancake with podi, ghee, and vegetables.", "185.00", True),
            ("Chicken 65", "Starters", "Crispy, spice-tossed chicken with curry leaves.", "260.00", False),
            ("Filter Coffee", "Beverages", "Strong South Indian coffee poured the traditional way.", "65.00", True),
        ),
    },
    {
        "name": "Aundh Tandoor House",
        "slug": "aundh-tandoor-house",
        "cuisine": "Tandoori",
        "description": "Smoky tandoor favourites, warm breads, and hearty North Indian plates.",
        "address": "Aundh, Pune",
        "latitude": "18.5606",
        "longitude": "73.8077",
        "opening_hours": "12:00 PM - 11:00 PM",
        "items": (
            ("Tandoori Chicken", "Starters", "Yoghurt-marinated chicken roasted in the clay oven.", "360.00", False),
            ("Achari Paneer Tikka", "Starters", "Paneer grilled with tangy pickling spices.", "250.00", True),
            ("Chicken Tikka Roll", "Wraps", "Tandoori chicken wrapped with onions and mint chutney.", "220.00", False),
            ("Dal Tadka", "Main Course", "Yellow lentils finished with cumin and garlic tempering.", "190.00", True),
            ("Butter Naan", "Breads", "Soft tandoor-baked naan brushed with butter.", "55.00", True),
        ),
    },
    {
        "name": "Pune Street Kitchen",
        "slug": "pune-street-kitchen",
        "cuisine": "Maharashtrian",
        "description": "Pune street-food comfort with bold chutneys and homestyle thalis.",
        "address": "Fergusson College Road, Pune",
        "latitude": "18.5195",
        "longitude": "73.8412",
        "opening_hours": "8:00 AM - 10:30 PM",
        "items": (
            ("Kolhapuri Misal Pav", "Street Food", "Sprouted matki topped with farsan, tari, and pav.", "150.00", True),
            ("Mumbai Vada Pav", "Street Food", "Spiced potato fritter in a soft bun with chutneys.", "65.00", True),
            ("Sabudana Khichdi", "Breakfast", "Pearl tapioca tossed with peanuts, potato, and lime.", "130.00", True),
            ("Spicy Chicken Thali", "Thalis", "Chicken rassa with rice, bhakri, salad, and solkadhi.", "290.00", False),
            ("Sol Kadhi", "Beverages", "Cooling kokum and coconut milk drink.", "70.00", True),
        ),
    },
    {
        "name": "Biryani Junction",
        "slug": "biryani-junction",
        "cuisine": "Biryani",
        "description": "Dum-cooked biryanis layered with fragrant rice and freshly ground masala.",
        "address": "Hadapsar, Pune",
        "latitude": "18.5089",
        "longitude": "73.9260",
        "opening_hours": "11:30 AM - 11:30 PM",
        "items": (
            ("Hyderabadi Chicken Dum Biryani", "Biryani", "Aromatic basmati rice sealed and slow-cooked with chicken.", "310.00", False),
            ("Mutton Dum Biryani", "Biryani", "Tender mutton and saffron rice, cooked dum-style.", "390.00", False),
            ("Vegetable Dum Biryani", "Biryani", "Seasonal vegetables, basmati rice, and warming spices.", "245.00", True),
            ("Chicken Seekh Kebab", "Starters", "Smoky minced chicken kebabs with mint dip.", "250.00", False),
            ("Double Ka Meetha", "Dessert", "Hyderabadi bread pudding with saffron and nuts.", "140.00", True),
        ),
    },
    {
        "name": "Wok & Roll",
        "slug": "wok-and-roll",
        "cuisine": "Indo-Chinese",
        "description": "Wok-fired noodles, sizzling sauces, and Indo-Chinese favourites.",
        "address": "Viman Nagar, Pune",
        "latitude": "18.5679",
        "longitude": "73.9143",
        "opening_hours": "12:00 PM - 11:00 PM",
        "items": (
            ("Veg Hakka Noodles", "Noodles", "Wok-tossed noodles with crunchy seasonal vegetables.", "210.00", True),
            ("Chicken Hakka Noodles", "Noodles", "Wok-tossed noodles with chicken and spring onion.", "260.00", False),
            ("Chilli Paneer", "Starters", "Crisp paneer tossed in a spicy Indo-Chinese sauce.", "240.00", True),
            ("Chicken Manchurian", "Main Course", "Juicy chicken bites in a savoury ginger-garlic gravy.", "280.00", False),
            ("Schezwan Fried Rice", "Rice", "Smoky fried rice with house-made Schezwan sauce.", "225.00", True),
        ),
    },
    {
        "name": "Little Oven Cafe",
        "slug": "little-oven-cafe",
        "cuisine": "Cafe & Bakery",
        "description": "Fresh bakes, cosy sandwiches, and a little something sweet with your coffee.",
        "address": "Shivajinagar, Pune",
        "latitude": "18.5308",
        "longitude": "73.8475",
        "opening_hours": "8:30 AM - 10:00 PM",
        "items": (
            ("Butter Croissant", "Bakery", "Flaky, golden croissant baked fresh each morning.", "130.00", True),
            ("Grilled Cheese Melt", "Sandwiches", "Toasted sourdough with three melted cheeses.", "210.00", True),
            ("Chicken Club Sandwich", "Sandwiches", "Grilled chicken, lettuce, tomato, and house mayo.", "260.00", False),
            ("Chocolate Brownie", "Dessert", "Fudgy dark chocolate brownie with walnuts.", "145.00", True),
            ("Classic Cold Coffee", "Beverages", "Chilled coffee blended smooth with milk.", "150.00", True),
        ),
    },
)


class Command(BaseCommand):
    help = "Create or update sample restaurants and menu items."

    def add_arguments(self, parser):
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Only add sample data when no restaurants exist.",
        )

    def handle(self, *args, **options):
        if options["if_empty"] and Restaurant.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    "Sample data not added because restaurants already exist."
                )
            )
            return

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

            for name, category, description, price, is_vegetarian in items:
                slug = slugify(name)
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
                f"{Restaurant.objects.filter(is_active=True).count()} active restaurants and "
                f"{MenuItem.objects.filter(is_available=True).count()} available menu items "
                f"({restaurants_created} restaurants and {items_created} items created)."
            )
        )
