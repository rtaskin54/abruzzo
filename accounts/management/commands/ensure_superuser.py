"""Create a superuser from env vars if it doesn't exist yet (idempotent deploy bootstrap).

Render free tier'da Shell yok → createsuperuser elle çalıştırılamıyor.
Bu komut startCommand'da çalışır; kullanıcı zaten varsa hiçbir şey yapmaz,
böylece her restart'ta güvenle tekrar çağrılabilir (boot'u kırmaz).

    DJANGO_SUPERUSER_USERNAME=admin \
    DJANGO_SUPERUSER_EMAIL=admin@example.com \
    DJANGO_SUPERUSER_PASSWORD=... \
    python manage.py ensure_superuser
"""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "DJANGO_SUPERUSER_* env'lerinden süper kullanıcı oluşturur; varsa atlar."

    def handle(self, *args, **options):
        User = get_user_model()
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "")

        if not username or not password:
            self.stdout.write("DJANGO_SUPERUSER_USERNAME/PASSWORD env yok — atlandı.")
            return

        if User.objects.filter(username=username).exists():
            self.stdout.write(f"Süper kullanıcı '{username}' zaten var — atlandı.")
            return

        User.objects.create_superuser(username=username, email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f"Süper kullanıcı '{username}' oluşturuldu."))
