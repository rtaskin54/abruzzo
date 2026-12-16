"""iyzico sandbox'ında iptal/iade denemesi (PR #70). DB'ye dokunmaz; yalnızca sandbox'a gider.

Çalıştırma (depo kökünde; IYZICO_* .env'de):
  DEBUG=True PYTHONUTF8=1 venv/Scripts/python.exe manage.py shell -c \
    "exec(open('.scratch/abruzzo-eticaret/sandbox/iade_denemesi.py', encoding='utf-8').read())"
Ödemeler iyzico'nun herkese açık test kartlarıyla, 3D'siz `/payment/auth` ile açılır
(Checkout Form tarayıcı ister); iptal/iade istemcisi PR'daki kodun aynısıdır.
"""
import time
from decimal import Decimal

from django.conf import settings

from orders import iyzico

assert "sandbox" in settings.IYZICO_BASE_URL, "Yalnızca sandbox!"
assert settings.IYZICO_API_KEY, "IYZICO_API_KEY yok (.env)"

ADDR = {"contactName": "Deneme Alıcı", "city": "Istanbul", "country": "Turkey",
        "address": "Deneme Cad. 1, Kadikoy"}
ITEMS = [("I1", "Elbise", Decimal("600")), ("KARGO", "Kargo", Decimal("49.9"))]


def pay(card, tag):
    conv = f"IADE-{tag}-{int(time.time())}"
    items = [{"id": i, "name": n, "category1": "Giyim", "itemType": "PHYSICAL",
              "price": iyzico.amount(p)} for i, n, p in ITEMS]
    if settings.IYZICO_SUBMERCHANT_KEY:
        for it in items:
            it["subMerchantKey"] = settings.IYZICO_SUBMERCHANT_KEY
            it["subMerchantPrice"] = it["price"]
    total = iyzico.amount(sum(p for *_, p in ITEMS))
    data = iyzico._post("/payment/auth", {
        "locale": "tr", "conversationId": conv, "price": total, "paidPrice": total,
        "currency": "TRY", "installment": 1, "basketId": conv, "paymentChannel": "WEB",
        "paymentGroup": "PRODUCT",
        "paymentCard": {"cardHolderName": "Deneme Alici", "cardNumber": card,
                        "expireMonth": "12", "expireYear": "2030", "cvc": "123",
                        "registerCard": 0},
        "buyer": {"id": "1", "name": "Deneme", "surname": "Alici", "gsmNumber": "+905350000000",
                  "email": "deneme@example.com", "identityNumber": iyzico.SANDBOX_IDENTITY_NUMBER,
                  "registrationAddress": ADDR["address"], "ip": "85.34.78.112",
                  "city": "Istanbul", "country": "Turkey"},
        "shippingAddress": ADDR, "billingAddress": ADDR, "basketItems": items,
    })
    if data.get("status") != "success":
        print(f"[{tag}] ÖDEME BAŞARISIZ: {data.get('errorCode')} {data.get('errorMessage')}")
        return None, conv, []
    txs = [(t["itemId"], str(t["paymentTransactionId"]), Decimal(str(t["paidPrice"])))
           for t in data.get("itemTransactions", [])]
    print(f"[{tag}] ödeme {data['paymentId']} fraudStatus={data.get('fraudStatus')} kalemler={txs}")
    return str(data["paymentId"]), conv, txs


def attempt(label, fn):
    try:
        print(f"  {label}: BAŞARILI, referans={fn()!r}")
    except iyzico.IyzicoRejected as exc:
        print(f"  {label}: REDDEDİLDİ kod={exc.code} mesaj={exc}")
    except iyzico.IyzicoError as exc:
        print(f"  {label}: HATA (sonuç bilinmiyor) {exc}")


GOOD = "5528790000000008"
NO_REFUND = "5406670000000009"  # TC-REF-07: ödeme olur, iptal/iade olmaz

pid, conv, txs = pay(GOOD, "A")
if pid:
    attempt("A iptal (aynı gün)", lambda: iyzico.cancel_payment(pid, conversation_id=conv))
    attempt("A ikinci iptal", lambda: iyzico.cancel_payment(pid, conversation_id=conv))
    attempt("A iptalden sonra kalem iadesi",
            lambda: iyzico.refund_transaction(txs[0][1], txs[0][2], conversation_id=conv))

pid, conv, txs = pay(GOOD, "B")
if pid:
    for item_id, tx, price in txs:
        attempt(f"B kalem iadesi {item_id} {price}",
                lambda tx=tx, price=price: iyzico.refund_transaction(tx, price, conversation_id=conv))
    attempt("B kalanı aşan ikinci iade",
            lambda: iyzico.refund_transaction(txs[0][1], txs[0][2], conversation_id=conv))
    attempt("B iadeden sonra iptal", lambda: iyzico.cancel_payment(pid, conversation_id=conv))

pid, conv, txs = pay(NO_REFUND, "C")
if pid:
    attempt("C iptal (iadesiz kart)", lambda: iyzico.cancel_payment(pid, conversation_id=conv))
    if txs:
        attempt("C kalem iadesi (iadesiz kart)",
                lambda: iyzico.refund_transaction(txs[0][1], txs[0][2], conversation_id=conv))
