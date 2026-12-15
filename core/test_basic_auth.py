import base64

from django.conf import settings
from django.test import TestCase, override_settings


def basic(user, password):
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"HTTP_AUTHORIZATION": f"Basic {token}"}


@override_settings(BASIC_AUTH_PASSWORD="gizli-demo")
class BasicAuthEnabledTests(TestCase):
    def test_request_without_credentials_is_challenged(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("Basic", resp["WWW-Authenticate"])

    def test_correct_password_is_let_through(self):
        resp = self.client.get("/", **basic("musteri", "gizli-demo"))
        self.assertEqual(resp.status_code, 200)

    def test_wrong_password_is_challenged(self):
        resp = self.client.get("/", **basic("musteri", "yanlis"))
        self.assertEqual(resp.status_code, 401)

    def test_robots_txt_needs_no_password(self):
        resp = self.client.get("/robots.txt")
        self.assertEqual(resp.status_code, 200)

    def test_iyzico_callback_needs_no_password(self):
        # The route itself arrives with #38; here we only need it to pass the
        # gate (a 404 from URL resolution, not a 401 challenge).
        resp = self.client.post(settings.IYZICO_CALLBACK_PATH, {"token": "x"})
        self.assertNotEqual(resp.status_code, 401)

    @override_settings(IYZICO_CALLBACK_PATH="/baska/callback/")
    def test_exempt_callback_follows_the_setting(self):
        self.assertNotEqual(self.client.post("/baska/callback/").status_code, 401)

    def test_near_miss_of_exempt_path_is_still_gated(self):
        resp = self.client.get("/robots.txt.bak")
        self.assertEqual(resp.status_code, 401)

    def test_malformed_header_is_challenged(self):
        resp = self.client.get("/", HTTP_AUTHORIZATION="Basic !!!not-base64")
        self.assertEqual(resp.status_code, 401)


@override_settings(BASIC_AUTH_PASSWORD="")
class BasicAuthDisabledTests(TestCase):
    def test_site_is_open_without_password_configured(self):
        self.assertEqual(self.client.get("/").status_code, 200)


class RobotsTxtTests(TestCase):
    def test_robots_txt_blocks_whole_site(self):
        resp = self.client.get("/robots.txt")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp["Content-Type"].startswith("text/plain"))
        lines = resp.content.decode().splitlines()
        self.assertIn("User-agent: *", lines)
        self.assertIn("Disallow: /", lines)
        self.assertFalse(any(line.startswith("Allow") for line in lines))


class NoindexHeaderTests(TestCase):
    def test_page_response_carries_noindex(self):
        self.assertEqual(self.client.get("/")["X-Robots-Tag"], "noindex")

    def test_not_found_response_carries_noindex(self):
        resp = self.client.get("/yok-boyle-bir-sayfa/")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp["X-Robots-Tag"], "noindex")

    @override_settings(BASIC_AUTH_PASSWORD="gizli-demo")
    def test_auth_challenge_carries_noindex(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp["X-Robots-Tag"], "noindex")
