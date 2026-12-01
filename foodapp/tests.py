from django.test import Client, RequestFactory, SimpleTestCase, override_settings

from .views import server_error


class FriendlyErrorPageTests(SimpleTestCase):
    @override_settings(DEBUG=False)
    def test_not_found_handler_renders_friendly_page(self):
        response = Client().get("/route-that-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "We couldn't find that page", status_code=404)

    def test_server_error_handler_renders_without_application_context(self):
        response = server_error(RequestFactory().get("/"))

        self.assertEqual(response.status_code, 500)
        self.assertIn(b"Something went wrong", response.content)
