import random
import string

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.urls import reverse
from django.utils import timezone

from core.pricing import PriceBreakdown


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
        KART = "kart", "Kart"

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
    cod_fee = models.DecimalField("Kapıda ödeme farkı", max_digits=10, decimal_places=2, default=0)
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
    # --- kart ödemesi (iyzico Checkout Form) ---
    # Token 36 karakterlik UUID, ödeme kimliği ~8 hane: 64 Postgres'te bol bol yeter.
    iyzico_token = models.CharField("iyzico token", max_length=64, blank=True, db_index=True)
    iyzico_payment_id = models.CharField("iyzico ödeme kimliği", max_length=64, blank=True)
    paid_at = models.DateTimeField("Ödeme zamanı", null=True, blank=True)
    # --- para iadesi (orders/status.py: refund) ---
    refunded_at = models.DateTimeField("İade zamanı", null=True, blank=True)
    # Kart aynı gün iptal edildiyse iyzico'nun iptal referansı; kalem başına iadenin
    # referansları CardTransaction'da.
    iyzico_cancel_reference = models.CharField(
        "iyzico iptal referansı", max_length=64, blank=True)
    # Tembel temizliğin bu siparişi son sorguladığı an. Sonuçlanmayan sipariş sıranın
    # sonuna geçer, yenilerin önünü tıkamaz (services.release_abandoned_card_orders).
    payment_checked_at = models.DateTimeField(
        "Ödeme son kontrol", null=True, blank=True, editable=False)
    created_at = models.DateTimeField("Oluşturulma", auto_now_add=True)
    updated_at = models.DateTimeField("Güncelleme", auto_now=True)

    class Meta:
        verbose_name = "Sipariş"
        verbose_name_plural = "Siparişler"
        ordering = ["-created_at"]

    def __str__(self):
        return self.order_number

    @property
    def payment_policy(self):
        # payment_methods bu modülü içe aktarır; döngüyü kırmak için geç içe aktarma.
        from .payment_methods import policy_for
        return policy_for(self.payment_method)

    @property
    def breakdown(self):
        """Siparişin kayıtlı tutarlarından Tutar dökümü (sepetle aynı tip)."""
        return PriceBreakdown(self.subtotal, self.shipping_cost, self.cod_fee, self.total)

    @property
    def is_cancelled(self):
        return self.status == self.Status.CANCELLED

    @property
    def awaiting_online_payment(self):
        """Kart ödemesinin sonucu henüz gelmedi (PENDING + çevrimiçi yöntem)."""
        return self.status == self.Status.PENDING and self.payment_policy.pays_online

    @property
    def awaiting_bank_transfer(self):
        """Havale bekleniyor: Alıcı'ya banka bilgisi gösterilir."""
        return self.status == self.Status.PENDING and self.payment_policy.pays_by_bank_transfer

    def save(self, *args, **kwargs):
        if self.order_number:
            return super().save(*args, **kwargs)
        # Generate a unique number, relying on the DB unique constraint to catch
        # the rare race where two concurrent inserts pick the same value. Each
        # attempt is its own savepoint so a clash doesn't poison an outer
        # transaction (checkout runs inside transaction.atomic()).
        for _ in range(5):
            self.order_number = generate_order_number()
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                self.order_number = ""
        raise IntegrityError("Benzersiz sipariş numarası üretilemedi.")

    def get_absolute_url(self):
        return reverse("orders:order_detail", kwargs={"order_number": self.order_number})


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order, verbose_name="Sipariş", related_name="items", on_delete=models.CASCADE
    )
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


class CardTransaction(models.Model):
    """Ödenmiş Kart siparişinin bir sepet kalemi için iyzico kırılımı (itemTransactions).

    Gün sonundan sonra iade kalem başına yapılır (orders/refunds.py); `refunded_at`
    yarıda kalan bir iadenin kaldığı yerden sürmesini sağlar.
    """

    order = models.ForeignKey(
        Order, verbose_name="Sipariş", related_name="card_transactions",
        on_delete=models.CASCADE,
    )
    # iyzico'ya gönderilen sepet kalemi kimliği: "I<OrderItem.pk>" ya da "KARGO".
    item_id = models.CharField("Sepet kalemi", max_length=32)
    transaction_id = models.CharField("iyzico işlem kimliği", max_length=64)
    paid_price = models.DecimalField("Ödenen", max_digits=10, decimal_places=2)
    refunded_at = models.DateTimeField("İade zamanı", null=True, blank=True)
    refund_reference = models.CharField("iyzico iade referansı", max_length=64, blank=True)

    class Meta:
        verbose_name = "Kart işlemi"
        verbose_name_plural = "Kart işlemleri"
        constraints = [
            models.UniqueConstraint(fields=["order", "transaction_id"],
                                    name="unique_card_transaction_per_order"),
        ]

    def __str__(self):
        return f"{self.item_id} ({self.transaction_id})"
