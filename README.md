# Foodapp

A server-rendered food-ordering application built with Django 5, Django templates, and Bootstrap 5. The app includes a Pune starter catalog with cuisine, dish-category, vegetarian/non-vegetarian, and restaurant/dish search filters; optional browser-only nearby sorting; customer accounts; restaurant/menu management; a session cart; Razorpay test-mode checkout; order tracking; and an admin operations dashboard.

## Requirements

- Python 3.11 or newer (the project is pinned to Python 3.13.5 for Render).
- `pip`.
- Razorpay test API credentials for checkout; browsing, accounts, and cart work without them.

## Local setup (Windows PowerShell)

From the project directory:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set a private Django secret in `.env`, or generate one:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Set `SECRET_KEY` in `.env` to the generated value. For development, keep `DEBUG=True`. SQLite is used when `DATABASE_URL` is empty.

Apply migrations, add nine sample restaurants and 45 sample dishes, create an admin user, and start the development server:

```powershell
python manage.py migrate
python manage.py seed_food_data
python manage.py createsuperuser
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`. Admin users created with `createsuperuser` receive the `ADMIN` role. New public registrations always receive the `CUSTOMER` role.

To try Razorpay Checkout, add credentials from the Razorpay dashboard's **Test Mode** to `.env`:

```dotenv
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_test_key_secret
```

The key secret is only read by server-side payment services. Do not put it in templates, JavaScript, Git, or chat. Payments are disabled until both test-mode credentials are configured.

## Environment variables

| Variable | Purpose | Local default |
|---|---|---|
| `SECRET_KEY` | Django signing and session key; required | None |
| `DEBUG` | Django debug mode | `False` |
| `DATABASE_URL` | Optional database URL; SQLite is used when blank | Blank |
| `RAZORPAY_KEY_ID` | Razorpay **test-mode** public key ID | Blank |
| `RAZORPAY_KEY_SECRET` | Razorpay **test-mode** server-side secret | Blank |
| `ALLOWED_HOSTS` | Comma-separated Django hosts | `localhost,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated trusted origins, including scheme | Blank |
| `RENDER_EXTERNAL_HOSTNAME` | Render-provided hostname; added to allowed hosts and CSRF origins | Blank |
| `SECURE_SSL_REDIRECT` | Redirect HTTP in Django; leave `False` behind Render's HTTPS proxy | `False` |

`.env` is ignored by Git. `.env.example` contains placeholders only.

## Test and checks

```powershell
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

Payment and signature tests mock the Razorpay client, so the test suite does not contact the payment provider.

## URL guide

| URL | Description |
|---|---|
| `/` | Restaurant search, category/food-type filters, and pagination |
| `/restaurants/<slug>/` | Restaurant menu and menu filters |
| `/accounts/register/` | Customer registration |
| `/accounts/login/` | Session login |
| `/accounts/logout/` | CSRF-protected POST logout |
| `/accounts/profile/` | Signed-in user's profile |
| `/cart/` | Session cart and price summary |
| `/orders/checkout/` | Delivery address and server-priced checkout |
| `/orders/payment/<id>/` | Razorpay Checkout for the current user's pending order |
| `/payments/verify/` | CSRF-protected Razorpay payment verification POST |
| `/orders/history/` | Current user's order history |
| `/orders/track/<id>/` | Current user's order tracking page |
| `/orders/api/<id>/status/` | Authenticated JSON order-status endpoint |
| `/dashboard/` | Role-protected incoming orders and analytics |
| `/dashboard/orders/<id>/status/` | Role-protected order-status update POST |
| `/manage/restaurants/` | Admin-role restaurant CRUD |
| `/manage/menu-items/` | Admin-role menu-item CRUD |
| `/admin/` | Django admin |

## Architecture

- `foodapp/` owns Django settings, root URL configuration, and friendly error handlers.
- `accounts/` defines the `AbstractUser` role model, validated forms, login/profile views, and the reusable admin-role decorator.
- `restaurants/` contains restaurants, menu items, public catalog filters, admin-role CRUD pages, Django admin registrations, and the `seed_food_data` command.
- Restaurant cards show menu highlights and cuisine. The nearby control requests browser location only after the visitor taps it; coordinates stay client-side and are not submitted to the app.
- `cart/` stores only menu-item IDs and quantities in the session. Prices are read from the database, and a cart is limited to one restaurant.
- `orders/` owns order models and service functions. Checkout locks and re-reads available menu items, computes totals from current database prices, stores item-price snapshots, and creates the Razorpay order within a database transaction.
- `payments/` verifies Razorpay signatures on the server. A successful verification marks the order `PLACED` and clears the cart; an invalid signature marks it `PAYMENT_FAILED`.
- `dashboard/` uses role-protected views and ORM aggregates for incoming orders, daily revenue, and top-selling items. Status changes follow forward-only transitions.
- HTML is rendered with Django templates and Bootstrap 5. Vanilla JavaScript is limited to Razorpay Checkout and order-status polling.
- SQLite is the local default; `dj-database-url` and Psycopg enable PostgreSQL deployments.

## Render deployment

The repository includes a Render Blueprint in `render.yaml`, plus `build.sh` and `start.sh`. To deploy:

1. Push the project to a GitHub repository.
2. In Render, open **Blueprints**, choose **New Blueprint Instance**, and connect the repository containing `render.yaml`.
3. Review the Blueprint and apply it. It provisions the web service and PostgreSQL database.
4. In the Render service's environment settings, add `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` using test-mode values from Razorpay. Never add the secret to the repository.
5. Wait for the deploy to finish, then open the `.onrender.com` URL shown in Render.
6. Create an admin account from the Render Shell with `python manage.py createsuperuser`. Use the dashboard at `/dashboard/`.

The Blueprint uses Render's free plans for a no-cost demo; free service/database availability, sleep behavior, and persistence limits are governed by Render's current plan. Choose an appropriate persistent database plan before storing production customer/order data. Uploaded menu images currently use local media storage, which may be ephemeral on hosted instances; use persistent object storage for production uploads.

`build.sh` installs dependencies, collects static files for WhiteNoise, applies migrations, and adds the sample catalog only when the database has no restaurants. `start.sh` runs Gunicorn. Render provides the external hostname; Django adds it to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` automatically.

## Notes

- `setuptools<81` is constrained because the current Razorpay Python SDK imports `pkg_resources`; that legacy import is removed by newer Setuptools versions.
- The Razorpay integration deliberately rejects non-test key IDs. Replace this policy only if live payments are intentionally introduced and separately reviewed.
- Status polling uses a JSON endpoint every 10 seconds. Django Channels is not required.
