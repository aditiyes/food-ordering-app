from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse

from .decorators import admin_required
from .models import User


class AccountFlowTests(TestCase):
    def test_registration_creates_customer_and_starts_session(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "new_customer",
                "email": "customer@example.com",
                "first_name": "New",
                "last_name": "Customer",
                "password1": "A-safe-test-password-593!",
                "password2": "A-safe-test-password-593!",
            },
        )

        user = User.objects.get(username="new_customer")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("accounts:profile"))
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertTrue(user.check_password("A-safe-test-password-593!"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        User.objects.create_user(
            username="existing_customer",
            email="customer@example.com",
            password="A-safe-test-password-593!",
        )

        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "second_customer",
                "email": "CUSTOMER@example.com",
                "password1": "Another-safe-test-password-817!",
                "password2": "Another-safe-test-password-817!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with this email already exists.")
        self.assertFalse(User.objects.filter(username="second_customer").exists())

    def test_login_profile_update_and_post_only_logout(self):
        user = User.objects.create_user(
            username="profile_customer",
            email="profile@example.com",
            password="A-safe-test-password-593!",
        )

        login_response = self.client.post(
            reverse("accounts:login"),
            {"username": user.username, "password": "A-safe-test-password-593!"},
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertEqual(login_response.url, reverse("accounts:profile"))

        profile_response = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Updated",
                "last_name": "Customer",
                "email": "updated@example.com",
            },
        )
        self.assertEqual(profile_response.status_code, 302)
        user.refresh_from_db()
        self.assertEqual(user.email, "updated@example.com")
        self.assertEqual(user.first_name, "Updated")

        logout_url = reverse("accounts:logout")
        self.assertEqual(self.client.get(logout_url).status_code, 405)
        self.assertEqual(self.client.post(logout_url).status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_profile_requires_authentication(self):
        response = self.client.get(reverse("accounts:profile"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('accounts:profile')}",
        )

    def test_admin_required_restricts_view_by_role(self):
        @admin_required
        def protected_view(request):
            return HttpResponse("ok")

        request = RequestFactory().get("/admin-only/")
        request.user = AnonymousUser()
        self.assertEqual(protected_view(request).status_code, 302)

        customer = User.objects.create_user(
            username="regular_customer",
            password="A-safe-test-password-593!",
        )
        request.user = customer
        self.assertEqual(protected_view(request).status_code, 302)

        admin = User.objects.create_user(
            username="restaurant_admin",
            password="A-safe-test-password-593!",
            role=User.Role.ADMIN,
        )
        request.user = admin
        self.assertEqual(protected_view(request).status_code, 200)
