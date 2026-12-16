from django.test import TestCase


class VersionEndpointTests(TestCase):
    def test_version_endpoint_returns_active_status(self):
        response = self.client.get("/version/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["service"], "alpine-club")
        self.assertEqual(data["status"], "active")
        self.assertIn("version", data)
