from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .models import URL

User = get_user_model()
JSON = "application/json"
PW = "Str0ng-pass-99"


class HealthTest(TestCase):
    def test_health(self):
        self.assertEqual(self.client.get("/health/").status_code, 200)


class AuthTest(TestCase):
    def test_dashboard_requires_login(self):
        self.assertRedirects(self.client.get("/"), "/login/?next=/")

    def test_register_logs_in(self):
        r = self.client.post(
            "/register/", {"username": "ada", "password1": PW, "password2": PW})
        self.assertRedirects(r, "/")
        self.assertTrue(User.objects.filter(username="ada").exists())

    def test_register_password_mismatch(self):
        r = self.client.post(
            "/register/", {"username": "ada", "password1": PW, "password2": "nope"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_login_and_wrong_password(self):
        User.objects.create_user("ada", password=PW)
        self.assertEqual(self.client.post(
            "/login/", {"username": "ada", "password": "bad"}).status_code, 200)
        self.assertRedirects(self.client.post(
            "/login/", {"username": "ada", "password": PW}), "/")


class LinkTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ada", password=PW)
        self.client.force_login(self.user)

    def create(self, url="https://example.com", **kw):
        return self.client.post("/v1/urls/", {"long_url": url, **kw}, content_type=JSON)

    def test_create_and_duplicate(self):
        self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.create().status_code, 409)

    def test_invalid_url_and_reserved_alias(self):
        self.assertEqual(self.create("not a url").status_code, 400)
        self.assertEqual(self.create(alias="admin").status_code, 400)

    def test_api_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get("/v1/urls/").status_code, 302)

    def test_edit_and_delete(self):
        code = self.create().json()["code"]
        r = self.client.patch(f"/v1/urls/{code}/", {"long_url": "https://example.org", "alias": "my-link"},
                              content_type=JSON)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.delete(
            f"/v1/urls/{code}/").status_code, 204)

    def test_other_user_cannot_delete(self):
        code = self.create().json()["code"]
        self.client.force_login(User.objects.create_user("bob", password=PW))
        self.assertEqual(self.client.delete(
            f"/v1/urls/{code}/").status_code, 404)
        self.assertTrue(URL.objects.filter(short_code=code).exists())

    def test_redirect_counts_clicks_and_expiry(self):
        code = self.create().json()["code"]
        self.assertEqual(self.client.get(f"/{code}/").status_code, 302)
        self.assertEqual(URL.objects.get(short_code=code).clicks, 1)
        URL.objects.filter(short_code=code).update(
            expiry=timezone.now() - timedelta(days=1))
        self.assertEqual(self.client.get(f"/{code}/").status_code, 410)
        self.assertEqual(self.client.get("/zzzzzz/").status_code, 404)
