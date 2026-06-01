from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Address

User = get_user_model()
PW = "Str0ngPass!23"


class AddressModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )

    def _addr(self, **over):
        data = dict(user=self.user, title="Ev", full_name="Ada L", phone="555",
                    line1="Cadde 1", district="Kadıköy", city="İstanbul")
        data.update(over)
        return Address.objects.create(**data)

    def test_first_address_becomes_default(self):
        a = self._addr()
        self.assertTrue(a.is_default)

    def test_new_default_unsets_previous(self):
        a1 = self._addr()
        a2 = self._addr(title="İş", is_default=True)
        a1.refresh_from_db()
        self.assertFalse(a1.is_default)
        self.assertTrue(a2.is_default)

    def test_str(self):
        a = self._addr()
        self.assertEqual(str(a), "Ev · Ada L")
