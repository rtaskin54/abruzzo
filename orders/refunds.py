"""Kart ödemesinin tam iadesi (iyzico) ve iadede kullanılan kalem kırılımları.

`return_card_payment`'ı yalnızca orders/status.py'nin `refund` geçişi çağırır;
`record_transactions`'ı ödeme sonucu uygulanırken orders/services.py de çağırır.

Önce aynı gün iptal denenir: ödeme kimliğiyle, tek çağrı, tutarın tamamı. iyzico reddederse
(gün sonu geçmiş) her sepet kalemi (ürünler + kargo) kendi işlem kimliğiyle ayrı ayrı
iade edilir. iyzico'da idempotentlik anahtarı yok: iade edilen her kalem hemen
`CardTransaction.refunded_at` ile kaydedilir ve yarıda kalan iade yeniden denendiğinde
yalnızca kalan kalemler iade edilir. Kaynaklar: .scratch/abruzzo-eticaret/research/05-iyzico-iade-ucu.md.
"""
import logging
from decimal import Decimal

from django.utils import timezone

from . import iyzico
from .models import CardTransaction, Order

logger = logging.getLogger(__name__)

# iyzico: "Ödeme önceden iptal edilmiştir". Paranın tamamı zaten döndü: bizim zaman aşımına
# uğrayan iptalimiz, tüm kalemlerin iadesi ya da iyzico'nun fraud reddi (sandbox, research/05 §8).
ALREADY_CANCELLED = "5088"
# 5088 yanıtında iyzico referansı yok (sandbox): kayda referans yerine bu iz yazılır.
ALREADY_CANCELLED_MARK = "5088 (önceden iptal edilmiş)"
# iyzico'ya ulaşılamadı ya da yanıt doğrulanamadı: para dönmüş de olabilir, dönmemiş de.
CHECK_PANEL = "Tekrar denemeden önce iyzico panelinden ödemenin durumuna bakın."


class RefundFailed(Exception):
    """iyzico iadeyi yapmadı ya da yarıda kaldı. Mesaj admin'e gösterilir; o ana kadar
    iade edilen kalemler kayıtlıdır, sipariş durumu ve stok değişmez."""


def record_transactions(order, item_transactions):
    """retrieve sonucundaki kalem kırılımlarını saklar (zaten saklıysa dokunmaz)."""
    for tx in item_transactions:
        CardTransaction.objects.get_or_create(
            order=order, transaction_id=tx.transaction_id,
            defaults={"item_id": tx.item_id, "paid_price": tx.paid_price},
        )


def return_card_payment(order):
    """Kilitli Kart siparişinin parasını iyzico'dan tamamen geri verir; olmazsa RefundFailed.

    Para döndüğü anda kaydedilir, siparişin durumu değişmeden: iptal yolunda
    `order.iyzico_cancel_reference`, kalem başına iadede CardTransaction.
    """
    conversation_id = order.order_number
    if not order.card_transactions.filter(refunded_at__isnull=False).exists():
        try:
            reference = iyzico.cancel_payment(
                order.iyzico_payment_id, conversation_id=conversation_id)
        except iyzico.IyzicoRejected as exc:
            if _returned_earlier(order, exc):
                return
            logger.info("iyzico iptali reddetti (%s, %s): kalem başına iadeye geçiliyor",
                        order.order_number, exc.code)
        except iyzico.IyzicoError as exc:
            raise RefundFailed(f"iyzico'dan iptal sonucu alınamadı ({exc}). {CHECK_PANEL}") from exc
        else:
            _save_cancel_reference(order, reference)
            order.card_transactions.update(refunded_at=timezone.now(), refund_reference=reference)
            return

    for tx in _verified_transactions(order).filter(refunded_at__isnull=True):
        try:
            reference = iyzico.refund_transaction(
                tx.transaction_id, tx.paid_price, conversation_id=conversation_id)
        except iyzico.IyzicoRejected as exc:
            if _returned_earlier(order, exc):
                return
            raise RefundFailed(f"iyzico iadesi yapılamadı (kod {exc.code}): {exc}") from exc
        except iyzico.IyzicoError as exc:
            # Zaman aşımı, imza ya da tutar tutmuyor: kalem iade edilmiş sayılmaz, ama
            # yeniden deneme iyzico'da reddedilebilir (5093: kalan tutar aşıldı).
            raise RefundFailed(
                f"{tx.item_id} kalemi için iyzico'dan iade sonucu alınamadı ({exc}). "
                f"{CHECK_PANEL}") from exc
        tx.refunded_at = timezone.now()
        tx.refund_reference = reference
        tx.save(update_fields=["refunded_at", "refund_reference"])


def _returned_earlier(order, exc):
    """iyzico ret yanıtı `exc` ödemenin zaten tamamen iade edildiğini (5088) söylüyorsa
    kalan kalemleri iade edilmiş sayar ve True döner; başka bir retse False.

    Yanıtta referans olmadığından sipariş ve kalemlere ALREADY_CANCELLED_MARK yazılır;
    admin bu iadeyi bizim yapmadığımızı (ya da sonucunu alamadığımızı) buradan görür.
    """
    if exc.code != ALREADY_CANCELLED:
        return False
    logger.warning("iyzico: %s ödemesi önceden iptal edilmiş; iade tamamlanmış sayılıyor",
                   order.order_number)
    _save_cancel_reference(order, ALREADY_CANCELLED_MARK)
    order.card_transactions.filter(refunded_at__isnull=True).update(
        refunded_at=timezone.now(), refund_reference=ALREADY_CANCELLED_MARK)
    return True


def _save_cancel_reference(order, reference):
    order.iyzico_cancel_reference = reference
    Order.objects.filter(pk=order.pk).update(iyzico_cancel_reference=reference)


def _verified_transactions(order):
    """Siparişin saklı kalem kırılımları. Saklı değilse (bu iş öncesi ödenen siparişler)
    iyzico'dan token'la yeniden sorgulanıp saklanır."""
    if not order.card_transactions.exists():
        try:
            result = iyzico.retrieve(order.iyzico_token, conversation_id=order.order_number)
        except iyzico.IyzicoError as exc:
            raise RefundFailed(f"iyzico'dan ödeme kalemleri alınamadı: {exc}") from exc
        if (not result.succeeded or result.payment_id != order.iyzico_payment_id
                or not result.item_transactions):
            raise RefundFailed("iyzico'dan ödeme kalemleri alınamadı; iadeyi iyzico "
                               "panelinden yapın.")
        record_transactions(order, result.item_transactions)
    transactions = order.card_transactions.order_by("pk")
    paid = sum((tx.paid_price for tx in transactions), Decimal("0"))
    if paid != order.total:
        raise RefundFailed(f"iyzico kalemlerinin toplamı ({paid}) sipariş tutarını "
                           f"({order.total}) tutmuyor; iadeyi iyzico panelinden yapın.")
    return transactions
