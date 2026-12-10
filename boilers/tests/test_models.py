"""Django-level smoke tests. Run with: python manage.py test boilers"""
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from boilers.models import Boiler, Fuel


class SeedAndDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_carbon_setu", days=5)
        cls.user = get_user_model().objects.create_user("tester", password="pw12345!")

    def test_seed_creates_four_boilers(self):
        self.assertEqual(Boiler.objects.count(), 4)
        self.assertEqual(set(Boiler.objects.values_list("tag", flat=True)),
                         {"PTC-B1", "PRAG-B1", "GOMTI-B1", "AL-B1"})

    def test_dashboard_requires_login(self):
        res = self.client.get(reverse("dashboard"))
        self.assertEqual(res.status_code, 302)

    def test_dashboard_loads_when_logged_in(self):
        self.client.login(username="tester", password="pw12345!")
        res = self.client.get(reverse("dashboard"))
        self.assertEqual(res.status_code, 200)

    def test_simulate_api_returns_expected_shape(self):
        self.client.login(username="tester", password="pw12345!")
        boiler = Boiler.objects.get(tag="PTC-B1")
        fuel = Fuel.objects.filter(is_biofuel_candidate=True).first()
        res = self.client.get(reverse("api_simulate", args=[boiler.tag]), {"fuel": fuel.code, "pct": 20})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("scenario", data)
        self.assertIn("delta", data)
        self.assertGreaterEqual(data["delta"]["fossil_reduction_pct"], 0)

    def test_maintenance_page_loads(self):
        self.client.login(username="tester", password="pw12345!")
        res = self.client.get(reverse("maintenance"))
        self.assertEqual(res.status_code, 200)

    def test_generate_report(self):
        self.client.login(username="tester", password="pw12345!")
        fuel = Fuel.objects.filter(is_biofuel_candidate=True).first()
        res = self.client.post(reverse("report_list"), {
            "period_start": "2026-09-01", "period_end": "2026-09-30", "fuel": fuel.pk, "pct": 20,
        })
        self.assertEqual(res.status_code, 302)
