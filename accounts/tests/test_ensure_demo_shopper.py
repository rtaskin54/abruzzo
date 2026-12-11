from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from accounts.models import Address

User = get_user_model()

ENV = {
    "DEMO_SHOPPER_EMAIL": "Alici@Example.com",
    "DEMO_SHOPPER_PASSWORD": "demo-pass-123",
}


class EnsureDemoShopperTests(TestCase):
    @mock.patch.dict("os.environ", ENV, clear=False)
    def test_creates_shopper_who_can_log_in_with_email_and_has_default_address(self):
        call_command("ensure_demo_shopper", stdout=StringIO())

        self.assertTrue(self.client.login(username="alici@example.com", password="demo-pass-123"))
        user = User.objects.get(email="alici@example.com")
        self.assertFalse(user.is_staff or user.is_superuser)
        addresses = Address.objects.filter(user=user)
        self.assertEqual(addresses.count(), 1)
        self.assertTrue(addresses.get().is_default)

    @mock.patch.dict("os.environ", ENV, clear=False)
    def test_second_run_does_not_duplicate_account_or_address(self):
        call_command("ensure_demo_shopper", stdout=StringIO())
        call_command("ensure_demo_shopper", stdout=StringIO())

        self.assertEqual(User.objects.filter(email__iexact="alici@example.com").count(), 1)
        self.assertEqual(Address.objects.count(), 1)

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_skips_when_env_missing(self):
        call_command("ensure_demo_shopper", stdout=StringIO())

        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Address.objects.count(), 0)
