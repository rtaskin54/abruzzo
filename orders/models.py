import random
import string

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


def generate_order_number():
    """Human-readable order id: AB-YYYYMMDD-XXXX (XXXX = A-Z0-9)."""
    date = timezone.now().strftime("%Y%m%d")
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"AB-{date}-{suffix}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ödeme bekleniyor"
        CONFIRMED = "confirmed", "Onaylandı"
        SHIPPED = "shipped", "Kargoda"
        DELIVERED = "delivered", "Teslim edildi"
        CANCELLED = "cancelled", "İptal edildi"

    class PaymentMethod(models.TextChoices):
        HAVALE = "havale", "Havale / EFT"
        KAPIDA = "kapida", "Kapıda Ödeme"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Müşteri",
        related_name="orders",
        on_delete=models.PROTECT,
    )
    order_number = models.CharField(
        "Sipariş No", max_length=20, unique=True, editable=False
    )
    status = models.CharField(
        "Durum", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    payment_method = models.CharField(
        "Ödeme yöntemi", max_length=20, choices=PaymentMethod.choices
    )
    subtotal = models.DecimalField("Ara toplam", max_digits=10, decimal_places=2, default=0)
    shipping_cost = models.DecimalField("Kargo", max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField("Toplam", max_digits=10, decimal_places=2, default=0)
    # --- teslimat adresi anlık görüntüsü (snapshot) ---
    full_name = models.CharField("Ad Soyad", max_length=200)
    phone = models.CharField("Telefon", max_length=30)
    email = models.EmailField("E-posta")
    line1 = models.CharField("Adres", max_length=255)
    line2 = models.CharField("Adres (devam)", max_length=255, blank=True)
    district = models.CharField("İlçe", max_length=100)
    city = models.CharField("İl", max_length=100)
    postal_code = models.CharField("Posta kodu", max_length=20, blank=True)
    note = models.TextField("Sipariş notu", blank=True)
    created_at = models.DateTimeField("Oluşturulma", auto_now_add=True)
    updated_at = models.DateTimeField("Güncelleme", auto_now=True)

    class Meta:
        verbose_name = "Sipariş"
        verbose_name_plural = "Siparişler"
        ordering = ["-created_at"]

    def __str__(self):
        return self.order_number

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = self._generate_unique_number()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_unique_number():
        while True:
            num = generate_order_number()
            if not Order.objects.filter(order_number=num).exists():
                return num

    def get_absolute_url(self):
        return reverse("orders:order_detail", kwargs={"order_number": self.order_number})


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        verbose_name="Varyant",
        related_name="order_items",
        null=True,
        on_delete=models.SET_NULL,
    )
    # --- ürün anlık görüntüsü (snapshot) ---
    product_title = models.CharField("Ürün", max_length=200)
    size = models.CharField("Beden", max_length=40, blank=True)
    color = models.CharField("Renk", max_length=60, blank=True)
    unit_price = models.DecimalField("Birim fiyat", max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField("Adet")
    line_total = models.DecimalField("Tutar", max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "Sipariş kalemi"
        verbose_name_plural = "Sipariş kalemleri"

    def __str__(self):
        return f"{self.product_title} × {self.quantity}"
