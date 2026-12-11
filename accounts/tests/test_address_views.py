from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address

User = get_user_model()
PW = "Str0ngPass!23"


class AddressViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.other = User.objects.create_user(
            username="z@b.com", email="z@b.com", password=PW
        )
        self.client.force_login(self.user)

    def _form_data(self, **over):
        data = dict(title="Ev", full_name="Ada L", phone="555",
                    line1="Cadde 1", line2="", district="Kadıköy",
                    city="İstanbul", postal_code="34000")
        data.update(over)
        return data

    def test_list_requires_login(self):
        self.client.logout()
        resp = self.client.get(reverse("accounts:address_list"))
        self.assertRedirects(resp, f"/hesap/giris/?next={reverse('accounts:address_list')}")

    def test_create_address(self):
        resp = self.client.post(reverse("accounts:address_create"), self._form_data())
        self.assertRedirects(resp, reverse("accounts:address_list"))
        self.assertEqual(self.user.addresses.count(), 1)

    def test_create_with_next_redirects_back(self):
        url = reverse("accounts:address_create") + "?next=/sepet/odeme/"
        resp = self.client.post(url, self._form_data())
        self.assertRedirects(resp, "/sepet/odeme/", fetch_redirect_response=False)

    def test_edit_own_address(self):
        a = Address.objects.create(user=self.user, **self._form_data())
        resp = self.client.post(
            reverse("accounts:address_edit", args=[a.pk]),
            self._form_data(title="İş"),
        )
        self.assertRedirects(resp, reverse("accounts:address_list"))
        a.refresh_from_db()
        self.assertEqual(a.title, "İş")

    def test_cannot_edit_others_address(self):
        a = Address.objects.create(user=self.other, **self._form_data())
        resp = self.client.get(reverse("accounts:address_edit", args=[a.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_delete_own_address(self):
        a = Address.objects.create(user=self.user, **self._form_data())
        resp = self.client.post(reverse("accounts:address_delete", args=[a.pk]))
        self.assertRedirects(resp, reverse("accounts:address_list"))
        self.assertFalse(Address.objects.filter(pk=a.pk).exists())

    def test_list_shows_only_own_addresses(self):
        Address.objects.create(user=self.user, **self._form_data(title="Evim"))
        Address.objects.create(user=self.other, **self._form_data(title="Ofisi"))
        resp = self.client.get(reverse("accounts:address_list"))
        self.assertContains(resp, "Evim")
        self.assertNotContains(resp, "Ofisi")

    def test_deleting_default_promotes_another_address(self):
        first = Address.objects.create(user=self.user, **self._form_data(title="Ev"))
        second = Address.objects.create(user=self.user, **self._form_data(title="İş"))
        self.assertTrue(first.is_default)
        self.client.post(reverse("accounts:address_delete", args=[first.pk]))
        second.refresh_from_db()
        self.assertTrue(second.is_default)

    def test_cannot_delete_others_address(self):
        a = Address.objects.create(user=self.other, **self._form_data())
        resp = self.client.post(reverse("accounts:address_delete", args=[a.pk]))
        self.assertEqual(resp.status_code, 404)
