"""iyzico Checkout Form için ince istemci (SDK yok).

Ödeme: `initialize` (sipariş -> token + ödeme sayfası URL'si) ve `retrieve`
(token -> ödeme sonucu). Ayrıntılar ve doğrulanmış imza sıraları: spike #28.
Para iadesi: `cancel_payment` (aynı gün, ödeme kimliğiyle, tam) ve `refund_transaction`
(kalem başına). Kaynaklar: .scratch/abruzzo-eticaret/research/05-iyzico-iade-ucu.md.

- İstek kimlik doğrulaması IYZWSv2: HMAC-SHA256(secret, rnd + path + gövde).
  Gövde imzalanan dizenin AYNISI olarak gönderilir (`data=`, `json=` değil).
- İş hataları da HTTP 200 döner (`status: failure`): HTTP koduna değil `status`'a bakılır.
- Yanıt imzaları sabit zamanlı karşılaştırmayla doğrulanır. Başarısız yanıtlarda imza yoktur.
"""
import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from decimal import Decimal

import requests
from django.conf import settings

INITIALIZE_PATH = "/payment/iyzipos/checkoutform/initialize/auth/ecom"
RETRIEVE_PATH = "/payment/iyzipos/checkoutform/auth/ecom/detail"
CANCEL_PATH = "/payment/cancel"
REFUND_PATH = "/payment/refund"
TIMEOUT = (5, 20)  # (bağlanma, okuma) saniye
# Demo'da TCKN sorulmaz: iyzico'nun kendi örnek kimlik numarası gönderilir.
SANDBOX_IDENTITY_NUMBER = "74300864791"
SHIPPING_ITEM_ID = "KARGO"


class IyzicoError(Exception):
    """iyzico'ya ulaşılamadı, yanıt anlaşılamadı ya da istek reddedildi."""

    def __init__(self, message, code=""):
        self.code = code
        super().__init__(message)


class IyzicoRejected(IyzicoError):
    """iyzico isteği aldı ve reddetti (`status: failure`): sonuç kesin, işlem yapılmadı."""


@dataclass(frozen=True)
class CheckoutSession:
    token: str
    payment_page_url: str


@dataclass(frozen=True)
class ItemTransaction:
    """Ödenmiş bir sepet kaleminin iyzico kırılımı; kalem başına iade bunu ister."""

    item_id: str
    transaction_id: str
    paid_price: Decimal


@dataclass(frozen=True)
class PaymentResult:
    """retrieve sonucu. `succeeded` yalnızca imzalı ve başarılı ödemede True'dur."""

    status: str
    payment_status: str
    signature_valid: bool
    payment_id: str = ""
    paid_price: Decimal | None = None
    basket_id: str = ""
    conversation_id: str = ""
    fraud_status: int | None = None
    item_transactions: tuple[ItemTransaction, ...] = ()
    error_code: str = ""
    error_message: str = ""

    @property
    def succeeded(self):
        return (
            self.status == "success"
            and self.payment_status == "SUCCESS"
            and self.signature_valid
        )


def amount(value):
    """iyzico'nun fiyat biçimi: sondaki sıfırlar atılır (149.90 -> "149.9", 150.0 -> "150")."""
    text = format(Decimal(str(value)).normalize(), "f")
    return text


def _signature(text):
    return hmac.new(
        settings.IYZICO_SECRET_KEY.encode(), text.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _signature_ok(text, received):
    return bool(received) and hmac.compare_digest(_signature(text), str(received))


def _post(path, payload, timeout=TIMEOUT):
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    rnd = f"{int(time.time() * 1000)}{secrets.token_hex(4)}"
    auth = base64.b64encode(
        f"apiKey:{settings.IYZICO_API_KEY}&randomKey:{rnd}"
        f"&signature:{_signature(rnd + path + body)}".encode()
    ).decode()
    headers = {
        "Authorization": f"IYZWSv2 {auth}",
        "x-iyzi-rnd": rnd,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        resp = requests.post(
            settings.IYZICO_BASE_URL.rstrip("/") + path,
            data=body.encode("utf-8"),
            headers=headers,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise IyzicoError(f"iyzico'ya ulaşılamadı: {exc.__class__.__name__}") from exc
    try:
        data = json.loads(resp.text, parse_float=Decimal)
    except ValueError as exc:
        raise IyzicoError(f"iyzico yanıtı okunamadı (HTTP {resp.status_code})") from exc
    if not isinstance(data, dict):
        raise IyzicoError(f"iyzico yanıtı beklenmedik (HTTP {resp.status_code})")
    return data


def _split_name(full_name):
    parts = full_name.split()
    if len(parts) < 2:
        return full_name or "-", full_name or "-"
    return " ".join(parts[:-1]), parts[-1]


def _basket_items(order):
    items = [
        {
            "id": f"I{item.pk}",
            "name": item.product_title,
            "category1": "Giyim",
            "itemType": "PHYSICAL",
            "price": amount(item.line_total),
        }
        for item in order.items.all()
    ]
    if order.shipping_cost > 0:
        # Kargo ayrı kalem: kalemlerin toplamı sipariş tutarına eşit olmalı (hata 5062).
        items.append({
            "id": SHIPPING_ITEM_ID,
            "name": "Kargo",
            "category1": "Kargo",
            "itemType": "PHYSICAL",
            "price": amount(order.shipping_cost),
        })
    if settings.IYZICO_SUBMERCHANT_KEY:
        # Marketplace hesaplar (ör. herkese açık örnek sandbox anahtarları) her
        # kalemde subMerchantKey ister (hata 5077).
        for item in items:
            item["subMerchantKey"] = settings.IYZICO_SUBMERCHANT_KEY
            item["subMerchantPrice"] = item["price"]
    return items


def _address(order):
    address = {
        "contactName": order.full_name,
        "city": order.city,
        "country": "Turkey",
        "address": ", ".join(p for p in (order.line1, order.line2, order.district) if p),
    }
    if order.postal_code:
        address["zipCode"] = order.postal_code
    return address


def initialize(order, *, callback_url, buyer_ip):
    """Sipariş için Checkout Form başlatır. Başarıda token + ödeme sayfası URL'si döner.

    Taksit kapalıdır (yalnız tek çekim). Hata, imza uyuşmazlığı ya da zaman aşımında
    IyzicoError fırlatır.
    """
    name, surname = _split_name(order.full_name)
    address = _address(order)
    total = amount(order.total)
    payload = {
        "locale": "tr",
        "conversationId": order.order_number,
        "basketId": order.order_number,
        "price": total,
        "paidPrice": total,
        "currency": "TRY",
        "paymentGroup": "PRODUCT",
        "callbackUrl": callback_url,
        "enabledInstallments": [1],
        "buyer": {
            "id": str(order.user_id),
            "name": name,
            "surname": surname,
            "gsmNumber": order.phone,
            "email": order.email,
            "identityNumber": SANDBOX_IDENTITY_NUMBER,
            "registrationAddress": address["address"],
            "ip": buyer_ip,
            "city": order.city,
            "country": "Turkey",
            **({"zipCode": order.postal_code} if order.postal_code else {}),
        },
        "shippingAddress": address,
        "billingAddress": address,
        "basketItems": _basket_items(order),
    }
    data = _post(INITIALIZE_PATH, payload)
    if data.get("status") != "success":
        raise IyzicoError(
            data.get("errorMessage") or "iyzico isteği reddetti",
            code=str(data.get("errorCode", "")),
        )
    token = data.get("token", "")
    if not token or not _signature_ok(f"{data.get('conversationId')}:{token}", data.get("signature")):
        raise IyzicoError("iyzico yanıt imzası geçersiz")
    return CheckoutSession(token=token, payment_page_url=data.get("paymentPageUrl", ""))


def retrieve(token, *, conversation_id, timeout=TIMEOUT):
    """Token'ın ödeme sonucunu sorgular. Ulaşılamazsa IyzicoError fırlatır.

    `status: failure` yanıtları (ödenmemiş, reddedilmiş ya da bilinmeyen token)
    istisna değil, `succeeded == False` olan bir PaymentResult'tır. `timeout`
    (bağlanma, okuma) saniyedir; bir isteği bekleten çağıranlar kısaltabilir.
    """
    data = _post(RETRIEVE_PATH, {
        "locale": "tr", "conversationId": conversation_id, "token": token,
    }, timeout=timeout)
    status = data.get("status", "")
    payment_status = data.get("paymentStatus", "")
    signature_valid = False
    if status == "success" and data.get("signature"):
        try:
            signed = ":".join([
                str(payment_status), str(data.get("paymentId", "")),
                str(data.get("currency", "")), str(data.get("basketId", "")),
                str(data.get("conversationId", "")), amount(data.get("paidPrice")),
                amount(data.get("price")), str(data.get("token", "")),
            ])
        except (ArithmeticError, ValueError, TypeError):
            signed = None
        signature_valid = signed is not None and _signature_ok(signed, data["signature"])
    paid_price = data.get("paidPrice")
    fraud = data.get("fraudStatus")
    try:
        item_transactions = tuple(
            ItemTransaction(
                item_id=str(tx["itemId"]),
                transaction_id=str(tx["paymentTransactionId"]),
                paid_price=Decimal(str(tx["paidPrice"])),
            )
            for tx in data.get("itemTransactions") or ()
        )
    except (KeyError, TypeError, ArithmeticError, ValueError):
        item_transactions = ()
    return PaymentResult(
        status=status,
        payment_status=payment_status,
        signature_valid=signature_valid,
        payment_id=str(data.get("paymentId", "") or ""),
        paid_price=Decimal(str(paid_price)) if paid_price is not None else None,
        basket_id=str(data.get("basketId", "") or ""),
        conversation_id=str(data.get("conversationId", "") or ""),
        fraud_status=int(fraud) if fraud is not None else None,
        item_transactions=item_transactions,
        error_code=str(data.get("errorCode", "") or ""),
        error_message=str(data.get("errorMessage", "") or ""),
    )


def _rejected(data):
    return IyzicoRejected(
        data.get("errorMessage") or "iyzico isteği reddetti",
        code=str(data.get("errorCode", "") or ""),
    )


def cancel_payment(payment_id, *, conversation_id):
    """Ödemeyi iptal eder: tutarın tamamı, yalnızca ödemenin yapıldığı gün (gün sonundan
    önce). Başarıda iyzico'nun iptal referansını (cancelHostReference) döner.

    iyzico reddederse IyzicoRejected (ör. gün sonu geçmiş: iade gerekir), ulaşılamazsa
    IyzicoError fırlatır; ikincisinde sonuç bilinmez. İptal yanıtı imzasızdır: başarı,
    `status` ve geri dönen ödeme kimliğiyle kabul edilir.
    """
    data = _post(CANCEL_PATH, {
        "locale": "tr", "conversationId": conversation_id, "paymentId": payment_id,
    })
    if data.get("status") != "success":
        raise _rejected(data)
    if str(data.get("paymentId", "")) != str(payment_id):
        raise IyzicoError("iyzico iptal yanıtı başka bir ödemeye ait")
    return str(data.get("cancelHostReference") or data.get("hostReference") or "")


def refund_transaction(transaction_id, price, *, conversation_id):
    """Bir sepet kaleminin (paymentTransactionId) `price` tutarını iade eder. Başarıda
    iyzico'nun iade referansını (refundHostReference) döner.

    iyzico reddederse IyzicoRejected, ulaşılamazsa ya da yanıt imzası/tutarı tutmazsa
    IyzicoError fırlatır. İmza: paymentId:price:currency:conversationId.
    """
    data = _post(REFUND_PATH, {
        "locale": "tr", "conversationId": conversation_id,
        "paymentTransactionId": transaction_id, "price": amount(price), "currency": "TRY",
    })
    if data.get("status") != "success":
        raise _rejected(data)
    try:
        refunded = amount(data.get("price"))
        signed = ":".join([
            str(data.get("paymentId", "")), refunded,
            str(data.get("currency", "")), str(data.get("conversationId", "")),
        ])
    except (ArithmeticError, ValueError, TypeError):
        signed = refunded = None
    if signed is None or not _signature_ok(signed, data.get("signature")):
        raise IyzicoError("iyzico iade yanıtının imzası geçersiz")
    if refunded != amount(price):
        raise IyzicoError(f"iyzico {refunded} iade etti, {amount(price)} istendi")
    return str(data.get("refundHostReference") or data.get("hostReference") or "")
