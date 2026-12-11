"""Create the test Alıcı (shopper) account + one address from env vars (idempotent).

Müşteri Demo'yu kendi başına gezebilsin diye hazır bir Alıcı hesabı (bkz.
docs/demo-turu.md). ensure_superuser ile aynı yapı: startCommand'da çalışır,
hesap zaten varsa hiçbir şey yapmaz, env yoksa atlar (boot'u kırmaz).

Kayıt formuyla aynı kural: username = e-posta (küçük harf), varsayılan User.

    DEMO_SHOPPER_EMAIL=alici@example.com \
    DEMO_SHOPPER_PASSWORD=... \
    python manage.py ensure_demo_shopper
"""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Address

DEMO_ADDRESS = {
    "title": "Ev",
    "full_name": "Demo Alıcı",
    "phone": "0555 000 00 00",
    "line1": "Örnek Mah. Deneme Sok. No: 1 D: 2",
    "district": "Kadıköy",
    "city": "İstanbul",
    "postal_code": "34710",
}


class Command(BaseCommand):
    help = "DEMO_SHOPPER_* env'lerinden test Alıcı hesabı + adres oluşturur; varsa atlar."

    def handle(self, *args, **options):
        User = get_user_model()
        email = os.environ.get("DEMO_SHOPPER_EMAIL", "").strip().lower()
        password = os.environ.get("DEMO_SHOPPER_PASSWORD")

        if not email or not password:
            self.stdout.write("DEMO_SHOPPER_EMAIL/PASSWORD env yok — atlandı.")
            return

        if User.objects.filter(email__iexact=email).exists():
            self.stdout.write(f"Test Alıcı '{email}' zaten var — atlandı.")
            return

        with transaction.atomic():
            user = User.objects.create_user(
                username=email, email=email, password=password, first_name="Demo", last_name="Alıcı"
            )
            Address.objects.create(user=user, **DEMO_ADDRESS)
        self.stdout.write(self.style.SUCCESS(f"Test Alıcı '{email}' ve adresi oluşturuldu."))
