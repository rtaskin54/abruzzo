import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from catalog.models import Favorite, Product

User = get_user_model()


class FavoriteModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u@x.com", email="u@x.com", password="pw")
        self.product = Product.objects.create(title="Bluz", base_price=Decimal("100.00"))

    def test_create_favorite(self):
        fav = Favorite.objects.create(user=self.user, product=self.product)
        self.assertEqual(fav.user, self.user)
        self.assertEqual(fav.product, self.product)
        self.assertIsNotNone(fav.created_at)

    def test_unique_together_user_product(self):
        Favorite.objects.create(user=self.user, product=self.product)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Favorite.objects.create(user=self.user, product=self.product)

    def test_related_name_favorites(self):
        Favorite.objects.create(user=self.user, product=self.product)
        self.assertEqual(self.user.favorites.count(), 1)


class FavoriteToggleViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u@x.com", email="u@x.com", password="pw")
        self.product = Product.objects.create(title="Bluz", base_price=Decimal("100.00"))
        self.url = reverse("catalog:favorite_toggle")

    def test_requires_login(self):
        resp = self.client.post(self.url, {"product_id": self.product.id})
        self.assertIn(resp.status_code, (302, 403))
        self.assertEqual(Favorite.objects.count(), 0)

    def test_toggle_adds_then_removes(self):
        self.client.force_login(self.user)

        resp = self.client.post(self.url, {"product_id": self.product.id})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["favorited"])
        self.assertEqual(data["count"], 1)
        self.assertEqual(Favorite.objects.count(), 1)

        resp = self.client.post(self.url, {"product_id": self.product.id})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data["favorited"])
        self.assertEqual(data["count"], 0)
        self.assertEqual(Favorite.objects.count(), 0)

    def test_invalid_product_id(self):
        self.client.force_login(self.user)
        resp = self.client.post(self.url, {"product_id": 999999})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Favorite.objects.count(), 0)

    def test_get_not_allowed(self):
        self.client.force_login(self.user)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 405)

    def test_hidden_product_cannot_be_favorited(self):
        hidden = Product.objects.create(title="Gizli", base_price=Decimal("90.00"), is_active=False)
        self.client.force_login(self.user)
        resp = self.client.post(self.url, {"product_id": hidden.id})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Favorite.objects.count(), 0)

    def test_favorite_of_a_product_hidden_later_can_still_be_removed(self):
        Favorite.objects.create(user=self.user, product=self.product)
        Product.objects.filter(pk=self.product.pk).update(is_active=False)
        self.client.force_login(self.user)
        resp = self.client.post(self.url, {"product_id": self.product.id})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["favorited"])
        self.assertEqual(Favorite.objects.count(), 0)


class FavoritesPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u@x.com", email="u@x.com", password="pw")
        self.product = Product.objects.create(title="Benzersiz Favori Bluz", base_price=Decimal("100.00"))
        self.url = reverse("catalog:favorites")

    def test_member_favorites_server_rendered(self):
        self.client.force_login(self.user)
        Favorite.objects.create(user=self.user, product=self.product)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["server_rendered"])
        # The favourited product is rendered directly in the page (no client fetch).
        self.assertContains(resp, "Benzersiz Favori Bluz")

    def test_guest_uses_client_fetch(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.context.get("server_rendered", False))
        self.assertNotContains(resp, "Benzersiz Favori Bluz")

    def test_guest_page_loads_local_favorites_from_list_endpoint(self):
        # Guest favourites live in localStorage; the page fetches their cards
        # from favorites_list.
        resp = self.client.get(self.url)
        self.assertContains(resp, reverse("catalog:favorites_list"))


class GuestFavoritesListTests(TestCase):
    def setUp(self):
        self.url = reverse("catalog:favorites_list")
        self.a = Product.objects.create(title="Krem Triko Kazak", base_price=Decimal("300.00"))
        self.b = Product.objects.create(title="Siyah Yüksek Bel Tayt", base_price=Decimal("200.00"))
        self.hidden = Product.objects.create(
            title="Gizli Bebek Body", base_price=Decimal("90.00"), is_active=False
        )

    def test_returns_cards_in_given_order(self):
        resp = self.client.get(self.url, {"ids": f"{self.b.id},{self.a.id}"})
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertLess(body.index("Siyah Yüksek Bel Tayt"), body.index("Krem Triko Kazak"))

    def test_skips_hidden_and_garbage_ids(self):
        resp = self.client.get(self.url, {"ids": f"{self.hidden.id},abc,{self.a.id}"})
        self.assertContains(resp, "Krem Triko Kazak")
        self.assertNotContains(resp, "Gizli Bebek Body")

    def test_no_ids_shows_empty_message(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, "Henüz favori ürününüz yok")


class FavoriteContextProcessorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u@x.com", email="u@x.com", password="pw")
        self.product = Product.objects.create(title="Bluz", base_price=Decimal("100.00"))
        self.url = reverse("catalog:favorites")

    def test_member_context_has_fav_ids(self):
        self.client.force_login(self.user)
        Favorite.objects.create(user=self.user, product=self.product)
        resp = self.client.get(self.url)
        self.assertIn(self.product.id, resp.context["user_fav_ids"])

    def test_guest_context_empty(self):
        resp = self.client.get(self.url)
        self.assertEqual(list(resp.context["user_fav_ids"]), [])


class FavoriteSyncViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u@x.com", email="u@x.com", password="pw")
        self.p1 = Product.objects.create(title="Bluz", base_price=Decimal("100.00"))
        self.p2 = Product.objects.create(title="Etek", base_price=Decimal("200.00"))
        self.url = reverse("catalog:favorite_sync")

    def _post(self, ids):
        return self.client.post(
            self.url, data=json.dumps({"ids": ids}), content_type="application/json"
        )

    def test_requires_login(self):
        resp = self._post([self.p1.id])
        self.assertIn(resp.status_code, (302, 403))
        self.assertEqual(Favorite.objects.count(), 0)

    def test_sync_creates_favorites(self):
        self.client.force_login(self.user)
        resp = self._post([self.p1.id, self.p2.id])
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["count"], 2)
        self.assertEqual(self.user.favorites.count(), 2)

    def test_sync_is_idempotent(self):
        self.client.force_login(self.user)
        self._post([self.p1.id, self.p2.id])
        resp = self._post([self.p1.id, self.p2.id])
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.user.favorites.count(), 2)

    def test_sync_merges_with_existing(self):
        self.client.force_login(self.user)
        Favorite.objects.create(user=self.user, product=self.p1)
        resp = self._post([self.p1.id, self.p2.id])
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.user.favorites.count(), 2)

    def test_sync_skips_hidden_products(self):
        hidden = Product.objects.create(title="Gizli", base_price=Decimal("90.00"), is_active=False)
        self.client.force_login(self.user)
        resp = self._post([self.p1.id, hidden.id])
        self.assertEqual(resp.json()["count"], 1)
        self.assertFalse(self.user.favorites.filter(product=hidden).exists())

    def test_sync_ignores_invalid_ids(self):
        self.client.force_login(self.user)
        resp = self._post([self.p1.id, 999999, "abc"])
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.user.favorites.count(), 1)

    def test_get_not_allowed(self):
        self.client.force_login(self.user)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 405)
