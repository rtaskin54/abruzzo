"""Prod güvenlik ayarları (#30).

Ayarlar import anında env'den okunduğu için her test `manage.py`'yi ayrı bir
süreçte, verilen env ile çalıştırır ve yalnız dışarıdan gözlenen sonuca
(çıkış kodu, çıktı) bakar.
"""
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Ayarları etkileyen env anahtarları: üst süreçten sızmasınlar.
_SETTINGS_KEYS = (
    "DEBUG", "SECRET_KEY", "ALLOWED_HOSTS", "EMAIL_BACKEND", "DATABASE_URL",
    "AWS_STORAGE_BUCKET_NAME", "CSRF_TRUSTED_ORIGINS", "SECURE_HSTS_SECONDS",
    "DJANGO_SETTINGS_MODULE",
)

PROD_ENV = {
    "DEBUG": "False",
    "SECRET_KEY": "x7#kq2!vz9@lm4$wp8^rt6&yb3*hn5(cj1)gd0-fs_ue+ia=oe",
    "ALLOWED_HOSTS": "demo.example.com",
}


def run_manage(*args, **env_overrides):
    env = {k: v for k, v in os.environ.items() if k not in _SETTINGS_KEYS}
    # Çocuk sürecin stdout/stderr'i Windows'ta yerel kod sayfasıyla (ör. cp1254)
    # yazılır, aşağıdaki encoding="utf-8" okuması ise UTF-8 bekler.
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, str(BASE_DIR / "manage.py"), *args],
        cwd=BASE_DIR, env=env, capture_output=True, text=True,
        encoding="utf-8", timeout=120,
    )


class SecretKeyTests(SimpleTestCase):
    def test_prod_refuses_to_start_without_secret_key(self):
        # Boş değer: olası bir yerel .env'deki SECRET_KEY'i de ezer.
        result = run_manage("check", **{**PROD_ENV, "SECRET_KEY": ""})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", result.stderr)

    def test_dev_starts_without_secret_key(self):
        result = run_manage("check", DEBUG="True", SECRET_KEY="")
        self.assertEqual(result.returncode, 0, result.stderr)


class EmailTests(SimpleTestCase):
    def test_prod_writes_email_to_console_instead_of_sending(self):
        result = run_manage("sendtestemail", "alici@example.com", **PROD_ENV)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("To: alici@example.com", result.stdout)


class DeployCheckTests(SimpleTestCase):
    def test_check_deploy_passes_without_warnings_in_prod_like_env(self):
        result = run_manage("check", "--deploy", "--fail-level", "WARNING", **PROD_ENV)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
