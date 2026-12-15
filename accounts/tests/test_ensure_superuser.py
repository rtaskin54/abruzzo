from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

User = get_user_model()

ENV = {
    "DJANGO_SUPERUSER_USERNAME": "admin",
    "DJANGO_SUPERUSER_EMAIL": "admin@example.com",
    "DJANGO_SUPERUSER_PASSWORD": "s3cret-pass",
}


class EnsureSuperuserTests(TestCase):
    @mock.patch.dict("os.environ", ENV, clear=False)
    def test_creates_when_missing(self):
        self.assertFalse(User.objects.filter(username="admin").exists())
        call_command("ensure_superuser", stdout=StringIO(), stderr=StringIO())
        u = User.objects.get(username="admin")
        self.assertTrue(u.is_superuser and u.is_staff)
        self.assertTrue(u.check_password("s3cret-pass"))

    @mock.patch.dict("os.environ", ENV, clear=False)
    def test_idempotent_when_exists(self):
        User.objects.create_superuser("admin", "admin@example.com", "s3cret-pass")
        call_command("ensure_superuser", stdout=StringIO(), stderr=StringIO())  # ikinci çağrı hata vermemeli
        self.assertEqual(User.objects.filter(username="admin").count(), 1)

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_skips_when_env_missing(self):
        call_command("ensure_superuser", stdout=StringIO(), stderr=StringIO())
        self.assertEqual(User.objects.count(), 0)
