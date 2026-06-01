# Plan 2 · Revizyon R1 (2026-06-01) — kapıda ödeme farkı + e-posta log'u

> Ana plan: `2026-06-01-plan2-adres-checkout-siparis.md`
> Spec kaynağı: `docs/superpowers/specs/2026-06-01-uyelik-checkout-design.md` (2026-06-01 revize).
>
> Bu doküman ana planın ilgili adımlarını **geçersiz kılar/genişletir**. Uygulama sırası: A→B→C Task 4 içinde/öncesi; D→F Task 7–9 içinde; G Task 7 Step 4 yerine.
>
> **#1 (checkout'tan adres ekleme) için değişiklik YOK** — Task 7 Step 8 checkout template'i zaten "Yeni adres ekle" linkini (`{% url 'accounts:address_create' %}?next={% url 'orders:checkout' %}`) içeriyor; adres formu da `?next` destekliyor (Task 5). Halihazırda planlı.

---

## A. Settings — `COD_FEE` (Task 1 settings bloğuna ek)

Task 1 commit'lendi; bu yeni bir edit. `config/settings.py` içindeki `# --- Orders / shipping ---` bloğunda `FREE_SHIPPING_THRESHOLD` satırından sonra ekle:

```python
COD_FEE = env.float("COD_FEE", default=29.90)
```

`.env.example` orders bloğuna ekle:

```dotenv
# COD_FEE=29.90
```

---

## B. `Order.cod_fee` alanı + migration (Task 2 sonrası)

`orders/models.py` — `Order` içinde `shipping_cost` ile `total` arasına:

```python
    cod_fee = models.DecimalField("Kapıda ödeme farkı", max_digits=10, decimal_places=2, default=0)
```

Sonra: `./venv/Scripts/python.exe manage.py makemigrations orders`
Beklenen: `orders/migrations/0002_order_cod_fee.py` (AddField). `manage.py check` temiz.

---

## C. Servis — `cod_fee_for` + toplam (Task 4 güncelleme)

`orders/services.py` — `shipping_for`'dan sonra ekle:

```python
def cod_fee_for(payment_method):
    """Kapida odemede yapilandirilabilir hizmet farki; diger yontemlerde 0."""
    if payment_method == Order.PaymentMethod.KAPIDA:
        return Decimal(str(settings.COD_FEE))
    return Decimal("0.00")
```

`create_order_from_cart` içinde `shipping = shipping_for(subtotal)` sonrası ve `Order.objects.create(...)` çağrısını güncelle:

```python
    shipping = shipping_for(subtotal)
    cod_fee = cod_fee_for(payment_method)
    status = (
        Order.Status.PENDING
        if payment_method == Order.PaymentMethod.HAVALE
        else Order.Status.CONFIRMED
    )

    order = Order.objects.create(
        user=user,
        status=status,
        payment_method=payment_method,
        subtotal=subtotal,
        shipping_cost=shipping,
        cod_fee=cod_fee,
        total=subtotal + shipping + cod_fee,
        full_name=address.full_name,
        phone=address.phone,
        email=user.email,
        line1=address.line1,
        line2=address.line2,
        district=address.district,
        city=address.city,
        postal_code=address.postal_code,
        note=note,
    )
```

**Servis testleri** (`orders/tests/test_services.py`):
- `test_creates_order_with_snapshots_and_decrements_stock` (havale) — ekle: `self.assertEqual(order.cod_fee, Decimal("0.00"))`; `total` zaten 449.90 (400 + 49.90 + 0) → değişmez.
- Yeni test:

```python
    def test_kapida_adds_cod_fee(self):
        cart = make_cart([(self.variant, 1)])
        order = create_order_from_cart(
            user=self.user, cart=cart, address=self.address,
            payment_method=Order.PaymentMethod.KAPIDA,
        )
        self.assertEqual(order.cod_fee, Decimal("29.90"))
        self.assertEqual(
            order.total, order.subtotal + order.shipping_cost + Decimal("29.90")
        )
```

Import güncelle: `from orders.services import OutOfStockError, cod_fee_for, create_order_from_cart, shipping_for`.

---

## D. Checkout view context (Task 7 Step 5 güncelleme)

`orders/views.py` `checkout` render context'ine `cod_fee` ekle (Alpine için sayısal; `total` havale bazını verir):

```python
    subtotal = cart.total
    shipping = shipping_for(subtotal)
    return render(request, "orders/checkout.html", {
        "cart": cart,
        "form": form,
        "subtotal": subtotal,
        "shipping": shipping,
        "cod_fee": settings.COD_FEE,   # kapida farki (Alpine ile toplama eklenir)
        "total": subtotal + shipping,  # havale bazi; kapida secilince Alpine +COD_FEE
    })
```

---

## E. Checkout template — Alpine canlı toplam + kapıda farkı satırı (Task 7 Step 8 yerine)

`templates/orders/checkout.html`'i şu sürümle değiştir (adres linki korunur; `<form>`'a Alpine state, ödeme bölümüne `@change`, özete kapıda farkı satırı + canlı toplam eklendi):

```html
{% extends "base.html" %}
{% load catalog_extras %}
{% block title %}Ödeme · Abruzzo{% endblock %}
{% block content %}
<div class="max-w-8xl mx-auto px-4 sm:px-6 lg:px-10 py-14">
  <h1 class="font-display text-4xl sm:text-5xl mb-10">Ödeme</h1>

  <form method="post" class="grid lg:grid-cols-3 gap-10 lg:gap-16"
        x-data="{
          payment: '{{ form.payment_method.value|default_if_none:'' }}',
          subtotal: {{ subtotal|stringformat:'.2f' }},
          shipping: {{ shipping|stringformat:'.2f' }},
          codFee: {{ cod_fee|stringformat:'.2f' }},
          get grandTotal() { return this.subtotal + this.shipping + (this.payment === 'kapida' ? this.codFee : 0); },
          fmt(n) { return new Intl.NumberFormat('tr-TR', {minimumFractionDigits:2, maximumFractionDigits:2}).format(n) + ' TL'; }
        }">
    {% csrf_token %}
    <div class="lg:col-span-2 flex flex-col gap-10">

      <section>
        <div class="flex items-center justify-between mb-4">
          <h2 class="font-display text-2xl">Teslimat Adresi</h2>
          <a href="{% url 'accounts:address_create' %}?next={% url 'orders:checkout' %}"
             class="label link-underline">Yeni adres ekle</a>
        </div>
        {% if form.address.errors %}<p class="text-clay text-sm mb-3">{{ form.address.errors|striptags }}</p>{% endif %}
        <div class="grid sm:grid-cols-2 gap-3">
          {% for radio in form.address %}
          <label class="flex gap-3 border border-line p-4 cursor-pointer hover:border-clay transition">
            {{ radio.tag }}
            <span class="text-sm text-ink-soft">{{ radio.choice_label }}</span>
          </label>
          {% endfor %}
        </div>
      </section>

      <section>
        <h2 class="font-display text-2xl mb-4">Ödeme Yöntemi</h2>
        {% if form.payment_method.errors %}<p class="text-clay text-sm mb-3">{{ form.payment_method.errors|striptags }}</p>{% endif %}
        <div class="flex flex-col gap-3" @change="payment = $event.target.value">
          {% for radio in form.payment_method %}
          <label class="flex gap-3 border border-line p-4 cursor-pointer hover:border-clay transition">
            {{ radio.tag }}
            <span class="text-sm">{{ radio.choice_label }}</span>
          </label>
          {% endfor %}
        </div>
        <p class="text-ink-soft text-xs mt-2" x-show="payment === 'kapida'" x-cloak>
          Kapıda ödemede <span x-text="fmt(codFee)"></span> hizmet farkı eklenir.
        </p>
      </section>

      <section>
        <h2 class="font-display text-2xl mb-4">Sipariş Notu</h2>
        {{ form.note }}
      </section>
    </div>

    <aside class="lg:col-span-1">
      <div class="border border-line p-7 lg:sticky lg:top-24">
        <h2 class="font-display text-2xl mb-6">Sipariş Özeti</h2>
        <div class="divide-y divide-line border-b border-line mb-4">
          {% for item in cart %}
          <div class="flex justify-between gap-3 py-3 text-sm">
            <span class="text-ink-soft">{{ item.product.title }} × {{ item.quantity }}</span>
            <span class="whitespace-nowrap">{{ item.line_total|tl }}</span>
          </div>
          {% endfor %}
        </div>
        <div class="flex justify-between py-2 text-sm">
          <span class="text-ink-soft">Ara Toplam</span><span>{{ subtotal|tl }}</span>
        </div>
        <div class="flex justify-between py-2 text-sm">
          <span class="text-ink-soft">Kargo</span>
          <span>{% if shipping %}{{ shipping|tl }}{% else %}Ücretsiz{% endif %}</span>
        </div>
        <div class="flex justify-between py-2 text-sm border-b border-line pb-4"
             x-show="payment === 'kapida'" x-cloak>
          <span class="text-ink-soft">Kapıda Ödeme Farkı</span>
          <span x-text="fmt(codFee)"></span>
        </div>
        <div class="flex justify-between items-baseline py-4">
          <span class="label">Toplam</span>
          <span class="font-display text-2xl" x-text="fmt(grandTotal)">{{ total|tl }}</span>
        </div>
        <button type="submit" class="btn btn-dark w-full">Siparişi Tamamla</button>
        <a href="{% url 'cart:detail' %}" class="block text-center label link-underline mt-5">Sepete Dön</a>
      </div>
    </aside>
  </form>
</div>
{% endblock %}
```

> **`x-cloak` notu:** `base.html`'de `[x-cloak]{display:none!important}` stili yoksa ekle (Alpine yüklenene kadar kapıda satırını gizler). Uygularken `grep x-cloak templates/base.html` ile doğrula.

---

## F. Onay / detay / e-posta şablonlarına kapıda farkı satırı

`templates/orders/order_confirmation.html` ve `templates/orders/order_detail.html` — özetteki **Kargo** satırından sonra ekle:

```html
    {% if order.cod_fee %}<div class="flex justify-between py-1 text-sm"><span class="text-ink-soft">Kapıda Ödeme Farkı</span><span>{{ order.cod_fee|tl }}</span></div>{% endif %}
```

`templates/orders/order_confirmation_email.txt` — `Kargo: ...` satırından sonra ekle:

```text
{% if order.cod_fee %}Kapıda Ödeme Farkı: {{ order.cod_fee }} TL
{% endif %}
```

---

## G. E-posta gönderimi — `logging` (Task 7 Step 4 yerine)

`orders/emails.py`'i `fail_silently=True` yerine try/except + logger ile yaz:

```python
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def send_order_confirmation_email(order):
    subject = f"Abruzzo · Siparişiniz alındı ({order.order_number})"
    body = render_to_string(
        "orders/order_confirmation_email.txt",
        {"order": order, "bank_info": settings.BANK_TRANSFER_INFO},
    )
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [order.email])
    except Exception:
        logger.exception(
            "Siparis onay e-postasi gonderilemedi: %s", order.order_number
        )
```

> `test_successful_order_clears_cart_and_emails` etkilenmez (konsol backend hata atmaz; `mail.outbox` dolar).

---

## R1 kapsam doğrulama
- **#1** checkout'tan adres ekleme → Task 7 template (zaten var). ✓
- **#2** kapıda farkı: settings (A) · model+migration (B) · servis+test (C) · view context (D) · checkout Alpine (E) · onay/detay/e-posta (F). ✓
- **#3** e-posta log'u → emails.py (G). ✓
