import io
from io import StringIO
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image

from catalog.models import Product, ProductImage

_MEDIA = tempfile.mkdtemp(prefix="warm-test-")


def _png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (1000, 1500), "navy").save(buf, format="PNG")
    return buf.getvalue()


@override_settings(MEDIA_ROOT=_MEDIA)
class WarmThumbnailsTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.product = Product.objects.create(title="Test Ürün", base_price=10)
        self.pi = ProductImage.objects.create(
            product=self.product,
            image=SimpleUploadedFile("t.png", _png_bytes(), content_type="image/png"),
        )

    def test_warms_all_aliases(self):
        from easy_thumbnails.models import Thumbnail

        self.assertEqual(Thumbnail.objects.count(), 0)
        call_command("warm_thumbnails", stdout=StringIO())
        # card, card2x, detail, thumb → 4 varyant cache'lenmeli
        self.assertEqual(Thumbnail.objects.count(), 4)

    def test_idempotent(self):
        from easy_thumbnails.models import Thumbnail

        call_command("warm_thumbnails", stdout=StringIO())
        call_command("warm_thumbnails", stdout=StringIO())  # ikinci çağrı yeni satır üretmemeli
        self.assertEqual(Thumbnail.objects.count(), 4)

    def test_respects_alias_arg(self):
        from easy_thumbnails.models import Thumbnail

        call_command("warm_thumbnails", "--aliases", "detail", stdout=StringIO())
        self.assertEqual(Thumbnail.objects.count(), 1)
