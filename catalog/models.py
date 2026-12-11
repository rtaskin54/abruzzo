from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.text import slugify

from .sizes import is_standard_size, sort_variants_by_size

# Map Turkish-specific characters to ASCII so slugify produces clean URLs
# (Django's slugify would otherwise drop ı, ş, ğ, ç, ö, ü).
_TR_MAP = str.maketrans(
    {
        "ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
        "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c",
    }
)


def tr_slugify(value: str) -> str:
    return slugify((value or "").translate(_TR_MAP))


def unique_slug(instance, value: str) -> str:
    base = tr_slugify(value) or "urun"
    model = type(instance)
    slug = base
    n = 2
    while model.objects.filter(slug=slug).exclude(pk=instance.pk).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Category(models.Model):
    name = models.CharField("Ad", max_length=120)
    slug = models.SlugField("Kısa ad", max_length=140, unique=True, blank=True)
    parent = models.ForeignKey(
        "self",
        verbose_name="Üst kategori",
        null=True,
        blank=True,
        related_name="children",
        on_delete=models.CASCADE,
    )
    image = models.ImageField("Görsel", upload_to="categories/", blank=True, null=True)
    description = models.TextField("Tanıtım", blank=True)
    order = models.PositiveIntegerField("Sıra", default=0)
    is_active = models.BooleanField("Aktif", default=True)

    class Meta:
        verbose_name = "Kategori"
        verbose_name_plural = "Kategoriler"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalog:category", kwargs={"slug": self.slug})


class Color(models.Model):
    name = models.CharField("Ad", max_length=60, unique=True)
    slug = models.SlugField("Kısa ad", max_length=70, unique=True, blank=True)
    hex = models.CharField("Renk kodu", max_length=7, blank=True, help_text="#RRGGBB")

    class Meta:
        verbose_name = "Renk"
        verbose_name_plural = "Renkler"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = tr_slugify(self.name)
        super().save(*args, **kwargs)


class Size(models.Model):
    name = models.CharField("Ad", max_length=20, unique=True)
    order = models.PositiveIntegerField("Sıra", default=0)

    class Meta:
        verbose_name = "Beden"
        verbose_name_plural = "Bedenler"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    title = models.CharField("Başlık", max_length=200)
    slug = models.SlugField("Kısa ad", max_length=220, unique=True, blank=True)
    description = models.TextField("Açıklama", blank=True)
    category = models.ForeignKey(
        Category,
        verbose_name="Kategori",
        related_name="products",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    base_price = models.DecimalField("Fiyat", max_digits=10, decimal_places=2, default=0)
    material = models.CharField("Materyal", max_length=200, blank=True)
    care_info = models.TextField("Ürün bakımı", blank=True)
    is_active = models.BooleanField("Aktif", default=True)
    is_featured = models.BooleanField("Öne çıkan", default=False)
    is_new = models.BooleanField("Yeni", default=False)
    order = models.PositiveIntegerField("Sıra", default=0)
    trendyol_id = models.CharField(
        "Trendyol ID", max_length=40, unique=True, null=True, blank=True
    )
    trendyol_url = models.URLField("Trendyol bağlantısı", max_length=500, blank=True)
    created_at = models.DateTimeField("Eklenme", auto_now_add=True)
    updated_at = models.DateTimeField("Güncellenme", auto_now=True)

    class Meta:
        verbose_name = "Ürün"
        verbose_name_plural = "Ürünler"
        ordering = ["order", "-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalog:product", kwargs={"slug": self.slug})

    @property
    def primary_image(self):
        img = self.images.first()
        return img.image if img else None

    @property
    def in_stock(self):
        return self.variants.filter(is_active=True, stock__gt=0).exists()

    @cached_property
    def selectable_variants(self):
        """Aktif varyantlar, beden kutularının sırasıyla (prefetch'li variants__size'dan)."""
        return sort_variants_by_size(v for v in self.variants.all() if v.is_active)

    @property
    def has_sizes(self):
        # Bedensiz Ürün = tek varyant (bedeni yok ya da "Standart"): beden bölümü yok.
        return len(self.selectable_variants) > 1

    @property
    def sold_out(self):
        return not any(v.in_stock for v in self.selectable_variants)

    @property
    def available_sizes(self):
        return Size.objects.filter(
            variants__product=self, variants__is_active=True
        ).distinct()

    @property
    def available_colors(self):
        return Color.objects.filter(
            variants__product=self, variants__is_active=True
        ).distinct()

    @property
    def badge(self):
        """Single merchandising badge for product cards, or None.

        Returns (label, kind) where kind maps to a colour in the template.
        Priority: out-of-stock > low-stock > featured > new. Computes from
        ``variants.all()`` so a prefetch keeps this query-free in card grids.
        """
        total = sum(v.stock for v in self.variants.all() if v.is_active)
        if total <= 0:
            return ("Tükendi", "muted")
        if total <= 3:
            return ("Son Parçalar", "clay")
        if self.is_featured:
            return ("Öne Çıkan", "ink")
        if self.is_new:
            return ("Yeni", "clay")
        return None


class ProductVariant(models.Model):
    product = models.ForeignKey(
        Product, related_name="variants", on_delete=models.CASCADE
    )
    size = models.ForeignKey(
        Size,
        related_name="variants",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    color = models.ForeignKey(
        Color,
        related_name="variants",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    barcode = models.CharField(
        "Barkod/SKU", max_length=64, unique=True, null=True, blank=True
    )
    price = models.DecimalField(
        "Fiyat",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Boşsa ürün fiyatı kullanılır",
    )
    stock = models.PositiveIntegerField("Stok", default=0)
    is_active = models.BooleanField("Aktif", default=True)

    class Meta:
        verbose_name = "Varyant"
        verbose_name_plural = "Varyantlar"
        ordering = ["size__order", "color__name"]
        unique_together = [("product", "size", "color")]

    def __str__(self):
        bits = [self.product.title]
        if self.size_id:
            bits.append(str(self.size))
        if self.color_id:
            bits.append(str(self.color))
        return " / ".join(bits)

    @property
    def effective_price(self):
        return self.price if self.price is not None else self.product.base_price

    @property
    def in_stock(self):
        return self.is_active and self.stock > 0

    @property
    def size_label(self):
        """Gösterilecek beden adı; bedensiz ya da "Standart" varyantta boş."""
        if not self.size_id or is_standard_size(self.size.name):
            return ""
        return self.size.name


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product, related_name="images", on_delete=models.CASCADE
    )
    image = models.ImageField("Görsel", upload_to="products/")
    alt = models.CharField("Alt metin", max_length=200, blank=True)
    color = models.ForeignKey(
        Color,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="images",
    )
    order = models.PositiveIntegerField("Sıra", default=0)

    class Meta:
        verbose_name = "Ürün görseli"
        verbose_name_plural = "Ürün görselleri"
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.product.title} #{self.order}"


class ProductAttribute(models.Model):
    """A single product specification (e.g. Kumaş Tipi: Örme), shown as a table."""

    product = models.ForeignKey(
        Product, related_name="attributes", on_delete=models.CASCADE
    )
    name = models.CharField("Özellik", max_length=80)
    value = models.CharField("Değer", max_length=160)
    order = models.PositiveIntegerField("Sıra", default=0)

    class Meta:
        verbose_name = "Ürün özelliği"
        verbose_name_plural = "Ürün özellikleri"
        ordering = ["order", "id"]
        unique_together = [("product", "name")]

    def __str__(self):
        return f"{self.name}: {self.value}"


class Favorite(models.Model):
    """A member's saved product. Guests keep favourites in localStorage; once
    logged in the DB is the source of truth (see favori sync endpoints)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="favorites", on_delete=models.CASCADE
    )
    product = models.ForeignKey(
        Product, related_name="favorited_by", on_delete=models.CASCADE
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Favori"
        verbose_name_plural = "Favoriler"
        ordering = ["-created_at"]
        unique_together = [("user", "product")]

    def __str__(self):
        return f"{self.user} ♥ {self.product}"
