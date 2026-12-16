from django.test import TestCase
from alpine_club.observability import sanitize_data


class ObservabilityTests(TestCase):
    def test_sensitive_data_is_masked(self):
        payload = {
            "username": "climber1",
            "password": "SuperSecretPassword123",
            "token": "ghp_secret_token_value",
            "nested": {"api_key": "12345"},
        }
        cleaned = sanitize_data(payload)
        self.assertEqual(cleaned["username"], "climber1")
        self.assertEqual(cleaned["password"], "[REDACTED]")
        self.assertEqual(cleaned["token"], "[REDACTED]")
        self.assertEqual(cleaned["nested"]["api_key"], "[REDACTED]")

    def test_metrics_endpoint_and_request_id(self):
        resp = self.client.get("/metrics")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("X-Request-ID", resp.headers)
        body = resp.content.decode("utf-8")
        self.assertIn("alpine_app_up 1", body)
        self.assertIn("alpine_club_ascents_total", body)
