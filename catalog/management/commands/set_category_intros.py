"""Seed short editorial intro texts on categories (idempotent, slug-based).

Sets `Category.description` for the known categories so the category pages get a
warm one-liner under the title. By default only fills empty descriptions (so
admin edits are preserved); pass --overwrite to replace existing ones.

    python manage.py set_category_intros
    python manage.py set_category_intros --overwrite
"""
from django.core.management.base import BaseCommand

from catalog.models import Category

INTROS = {
    "ust-giyim": "Bluz, gömlek, triko ve sweatshirt… Üst giyimin zamansız parçaları; günlük şıklıktan özel anlara her kombinin temeli.",  # noqa: E501
    "alt-giyim": "Pantolondan tayta modern siluetler ve rahat kesimler — her boya ve duruşa uyum sağlayan alt giyim seçkisi.",  # noqa: E501
    "sweatshirt": "Yumuşak dokular, rahat kalıplar. Hafta sonundan şehir içine geçen, sıcak ve şık sweatshirt'ler.",
    "kazak-triko": "İnce örgüden hacimli trikoya; mevsim geçişlerinin vazgeçilmezi, sarmalayan sıcaklıkta parçalar.",
    "bluz-gomlek": "Akıcı kumaşlar ve özenli detaylar. Ofisten davete uzanan, kadınsı ve zamansız bluz & gömlekler.",
    "tisort": "Gardırobun temeli: sade kesimler, kaliteli pamuk. Tek başına ya da katmanlı, her zaman doğru.",
    "atlet-bustiyer": "Katmanlamanın ilk adımı — hafif, rahat ve formu saran atlet & büstiyerler.",
    "pantolon": "Klasik kesimden modern bol paçaya; duruşunuzu tamamlayan, gün boyu rahat pantolonlar.",
    "tayt": "Esnek, saran ve rahat. Spordan günlük kombinlere uzanan, ikinci ten konforunda taytlar.",
    "elbise-tulum": "Tek parçada tamamlanan şıklık. Gündüzden geceye uzanan, sade çizgili elbise & tulumlar.",
    "bebek-cocuk": "Minikler için yumuşak kumaşlar ve sevimli detaylar — rahatça oynayıp büyümeleri için.",
}


class Command(BaseCommand):
    help = "Set editorial intro texts (Category.description) by slug."

    def add_arguments(self, parser):
        parser.add_argument("--overwrite", action="store_true", help="Replace existing descriptions too")

    def handle(self, *args, **opts):
        overwrite = opts["overwrite"]
        updated = skipped = missing = 0
        for slug, text in INTROS.items():
            cat = Category.objects.filter(slug=slug).first()
            if cat is None:
                missing += 1
                self.stderr.write(self.style.WARNING(f"  ! bulunamadı: {slug}"))
                continue
            if cat.description.strip() and not overwrite:
                skipped += 1
                continue
            cat.description = text
            cat.save(update_fields=["description"])
            updated += 1
        self.stdout.write(self.style.SUCCESS(
            f"Bitti. {updated} kategori metni yazıldı, {skipped} atlandı (zaten dolu), {missing} bulunamadı."
        ))
