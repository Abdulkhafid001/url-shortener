from django.test import TestCase


class HealthTest(TestCase):
    def test_health(self):
        self.assertEqual(self.client.get("/health/").status_code, 200)

    def test_duplicate_url_returns_409(self):
        body = {"longurl": "https://example.com"}
        self.client.post("/v1/urls/createurl/", body)
        r = self.client.post("/v1/urls/createurl/", body)
        self.assertEqual(r.status_code, 409)
