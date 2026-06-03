"""Tüm ürün görselleri için thumbnail varyantlarını üretir/kaydeder.

Neden: easy-thumbnails varyantları (card/card2x/detail/thumb) ilk istekte
ANLIK üretilir (kaynağı oku → Pillow resize → storage'a yaz). Remote storage'da
(R2) bu üretim yavaştır; PDP ~4 galeri görseli için 'detail' (900x1350) üretmek
gunicorn'un 30sn worker timeout'unu aşıp 500/502'ye yol açıyordu.

Bu komut tüm varyantları önceden üretir:
  - LOKAL çalıştırınca media/ altına dosyaları üretir → rclone ile R2'ye yüklenir
    (prod artık üretim yapmaz, yalnız hızlı exists() kontrolü yapar).
  - PROD'da çalıştırınca (dosyalar R2'de varsa) yalnız easy-thumbnails DB cache'ini
    doldurur (üretim yok → Pillow yok → OOM yok); cache Postgres'te kalıcı olduğundan
    sonraki PDP istekleri hiç storage'a gitmez → anında açılır.

İdempotent: var olan varyant yeniden üretilmez, güvenle tekrar çağrılabilir.
"""
from django.core.management.base import BaseCommand
from easy_thumbnails.files import get_thumbnailer

from catalog.models import ProductImage

DEFAULT_ALIASES = ["card", "card2x", "detail", "thumb"]


class Command(BaseCommand):
    help = "Ürün görselleri için thumbnail varyantlarını üretir/cache'ler (R2 ısıtma)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--aliases",
            nargs="*",
            default=DEFAULT_ALIASES,
            help=f"Isıtılacak alias'lar (varsayılan: {' '.join(DEFAULT_ALIASES)}).",
        )

    def handle(self, *args, **options):
        aliases = options["aliases"]
        qs = ProductImage.objects.exclude(image="").order_by("pk")
        total = qs.count()
        warmed = errors = 0

        self.stdout.write(f"{total} görsel × {len(aliases)} alias ısıtılıyor: {', '.join(aliases)}")
        for i, pi in enumerate(qs.iterator(), start=1):
            thumbnailer = get_thumbnailer(pi.image)
            for alias in aliases:
                try:
                    thumbnailer[alias]  # varsa cache'ten döner, yoksa üretir
                    warmed += 1
                except Exception as exc:  # noqa: BLE001 — tek görsel hatası tüm ısıtmayı kırmasın
                    errors += 1
                    self.stderr.write(f"  HATA {pi.image.name} [{alias}]: {exc}")
            if i % 50 == 0:
                self.stdout.write(f"  {i}/{total} görsel işlendi…")

        msg = f"Bitti: {total} görsel, {warmed} varyant ısıtıldı, {errors} hata."
        self.stdout.write(self.style.SUCCESS(msg) if not errors else self.style.WARNING(msg))
