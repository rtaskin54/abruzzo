# Plan 2 — Adres + Checkout + Sipariş Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a membership-gated, end-to-end order pipeline — address book, single-page checkout (Havale/EFT + Kapıda ödeme), atomic stock decrement with snapshots, order confirmation page + email, and "Siparişlerim"/"Adreslerim" in Hesabım.

**Architecture:** A new `orders` app owns `Order`/`OrderItem`, the atomic `create_order_from_cart` service, checkout/confirmation/list/detail views, and the confirmation email. The `accounts` app gains an `Address` model + address-book CRUD. The session `cart.Cart` is the input to checkout; on success the cart is cleared and stock is decremented under `select_for_update`. Order pages use the `orders:` URL namespace (mounted at root with full paths, the same multi-`include` pattern config already uses); address pages stay under `accounts:` (`hesap/` prefix). Snapshots (`product_title`, `unit_price`, address fields) are copied at order time so later price/product/address edits never alter history.

**Tech Stack:** Django 5.1 (FBV + `@login_required`, `transaction.atomic`, `select_for_update`, `F()` expressions), django-environ settings, Tailwind (CDN) + existing `.field`/`.btn`/`.label` CSS, `tl` template filter, console email backend in DEBUG, Playwright E2E, Django `TestCase`.

**Source spec:** `docs/superpowers/specs/2026-06-01-uyelik-checkout-design.md`

**Branch:** Work on a feature branch (e.g. `feat/orders-checkout`). Never commit to `main` directly. The executing skill creates/verifies the branch before Task 1.

---

## File Structure

**New `orders` app:**
- `orders/__init__.py`, `orders/apps.py` — app scaffold
- `orders/models.py` — `Order`, `OrderItem`, `generate_order_number()`
- `orders/services.py` — `create_order_from_cart`, `shipping_for`, `OutOfStockError`, `UnavailableLine`
- `orders/emails.py` — `send_order_confirmation_email`
- `orders/forms.py` — `CheckoutForm`
- `orders/views.py` — `checkout`, `order_confirmation`, `order_list`, `order_detail`
- `orders/urls.py` — `orders:` namespace, full paths
- `orders/admin.py` — `Order` admin + `OrderItem` inline
- `orders/migrations/` — schema
- `orders/tests/__init__.py`, `test_models.py`, `test_services.py`, `test_checkout.py`, `test_order_views.py`

**`accounts` app (modify):**
- `accounts/models.py` (create — currently empty) — `Address`
- `accounts/forms.py` — add `AddressForm`
- `accounts/views.py` — add `address_list`, `address_create`, `address_edit`, `address_delete`
- `accounts/urls.py` — add 4 address routes
- `accounts/admin.py` — register `Address`
- `accounts/tests/test_address.py` — address CRUD + ownership + default normalization

**Shared / config (modify):**
- `config/settings.py` — add `"orders"` to `INSTALLED_APPS`; shipping + bank settings
- `config/urls.py` — add `path("", include("orders.urls"))`
- `.env.example` — document new env vars

**Templates (new):**
- `templates/accounts/address_list.html`, `address_form.html`
- `templates/orders/checkout.html`, `order_confirmation.html`, `order_list.html`, `order_detail.html`
- `templates/orders/order_confirmation_email.txt`

**Templates (modify):**
- `templates/base.html` — add a global messages region above `{% block content %}`
- `templates/accounts/dashboard.html` — add Siparişlerim + Adreslerim cards
- `templates/cart/cart_detail.html` — enable the "Ödemeye Geç" button → `orders:checkout`

**E2E:**
- `tests/checkout.spec.ts` — register → adres ekle → sepete ekle → checkout → onay

---

## Conventions (read once)

- **Run tests:** `./venv/Scripts/python.exe manage.py test <labels> -v2` (Windows venv).
- **Make migrations:** `./venv/Scripts/python.exe manage.py makemigrations <app>`.
- **Money:** always `Decimal`; never float arithmetic on prices. Settings store floats but the service converts via `Decimal(str(...))`.
- **Templates:** extend `base.html`; use `{% load catalog_extras %}` for the `tl` filter; use existing classes `btn btn-dark`/`btn-outline`, `field`, `label`, `font-display`, `text-ink-soft`, `text-clay`, `border-line`.
- **Test password:** reuse `PW = "Str0ngPass!23"`. Create users with `User.objects.create_user(username=email, email=email, password=PW)`.

---

### Task 1: Orders app scaffold, settings, base.html messages

**Files:**
- Create: `orders/__init__.py`, `orders/apps.py`, `orders/migrations/__init__.py`, `orders/tests/__init__.py`
- Modify: `config/settings.py` (INSTALLED_APPS + shipping/bank block)
- Modify: `.env.example`
- Modify: `templates/base.html:225` (messages region)

- [ ] **Step 1: Scaffold the app package**

Create `orders/__init__.py` (empty).

Create `orders/apps.py`:

```python
from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"
    verbose_name = "Siparişler"
```

Create `orders/migrations/__init__.py` (empty) and `orders/tests/__init__.py` (empty).

- [ ] **Step 2: Register the app and add settings**

In `config/settings.py`, add `"orders"` to `INSTALLED_APPS` right after `"accounts"`:

```python
    # local
    "catalog",
    "cart",
    "core",
    "accounts",
    "orders",
]
```

Then append a new block after the `# --- Email ---` block (after the `DEFAULT_FROM_EMAIL` line, before `# --- Localization (Turkish) ---`):

```python
# --- Orders / shipping ---
SHIPPING_FLAT_FEE = env.float("SHIPPING_FLAT_FEE", default=49.90)
FREE_SHIPPING_THRESHOLD = env.float("FREE_SHIPPING_THRESHOLD", default=750.00)
BANK_TRANSFER_INFO = {
    "bank_name": env("BANK_NAME", default="Ziraat Bankası"),
    "account_holder": env("BANK_ACCOUNT_HOLDER", default="Abruzzo Tekstil Ltd. Şti."),
    "iban": env("BANK_IBAN", default="TR00 0000 0000 0000 0000 0000 00"),
}
```

- [ ] **Step 3: Document env vars**

Append to `.env.example`:

```dotenv
# --- Orders / shipping (optional; defaults in settings.py) ---
# SHIPPING_FLAT_FEE=49.90
# FREE_SHIPPING_THRESHOLD=750.00
# BANK_NAME=Ziraat Bankası
# BANK_ACCOUNT_HOLDER=Abruzzo Tekstil Ltd. Şti.
# BANK_IBAN=TR00 0000 0000 0000 0000 0000 00
```

- [ ] **Step 4: Add a global messages region to base.html**

In `templates/base.html`, find line 225 (`    {% block content %}{% endblock %}`) and insert the messages region immediately **before** it so flash messages render on every page:

```html
    {% if messages %}
    <div class="max-w-8xl mx-auto px-4 sm:px-6 lg:px-10 pt-6" role="status" aria-live="polite">
      {% for message in messages %}
      <div class="border-l-2 px-4 py-3 text-sm mb-2 {% if message.tags == 'error' %}border-clay text-clay bg-clay/5{% else %}border-ink text-ink bg-cream{% endif %}">
        {{ message }}
      </div>
      {% endfor %}
    </div>
    {% endif %}
    {% block content %}{% endblock %}
```

- [ ] **Step 5: Verify the app loads**

Run: `./venv/Scripts/python.exe manage.py check`
Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 6: Commit**

```bash
git add orders/__init__.py orders/apps.py orders/migrations/__init__.py orders/tests/__init__.py config/settings.py .env.example templates/base.html
git commit -m "feat(orders): scaffold orders app, shipping/bank settings, base messages region"
```

---

### Task 2: Order & OrderItem models

**Files:**
- Create: `orders/models.py`
- Create: `orders/tests/test_models.py`
- Create (generated): `orders/migrations/0001_initial.py`

- [ ] **Step 1: Write the failing test**

Create `orders/tests/test_models.py`:

```python
from decimal import Decimal

from django.test import TestCase

from orders.models import Order, OrderItem, generate_order_number


class OrderNumberTests(TestCase):
    def test_format_is_ab_date_suffix(self):
        num = generate_order_number()
        self.assertRegex(num, r"^AB-\d{8}-[A-Z0-9]{4}$")

    def test_save_autofills_unique_order_number(self):
        o1 = Order.objects.create(payment_method=Order.PaymentMethod.HAVALE,
                                   full_name="A", phone="1", email="a@b.com",
                                   line1="x", district="d", city="c")
        o2 = Order.objects.create(payment_method=Order.PaymentMethod.HAVALE,
                                   full_name="B", phone="2", email="b@b.com",
                                   line1="y", district="d", city="c")
        self.assertTrue(o1.order_number)
        self.assertNotEqual(o1.order_number, o2.order_number)


class OrderItemTests(TestCase):
    def test_str_and_fields(self):
        order = Order.objects.create(payment_method=Order.PaymentMethod.KAPIDA,
                                     full_name="A", phone="1", email="a@b.com",
                                     line1="x", district="d", city="c")
        item = OrderItem.objects.create(order=order, product_title="Elbise",
                                        size="M", color="Siyah",
                                        unit_price=Decimal("199.90"), quantity=2,
                                        line_total=Decimal("399.80"))
        self.assertEqual(str(item), "Elbise × 2")
        self.assertEqual(order.items.count(), 1)
```

Note: `user` is nullable-free (`PROTECT`) but these model-only tests omit it — set `user=None` is invalid, so add a user. Update both `Order.objects.create(...)` calls to include a user by adding this `setUp` to **each** test class:

```python
    def setUp(self):
        from django.contrib.auth import get_user_model
        self.user = get_user_model().objects.create_user(
            username="m@b.com", email="m@b.com", password="Str0ngPass!23")
```

and pass `user=self.user` to every `Order.objects.create(...)` above.

- [ ] **Step 2: Run test to verify it fails**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_models -v2`
Expected: FAIL — `ModuleNotFoundError` / `cannot import name 'Order'`.

- [ ] **Step 3: Write the models**

Create `orders/models.py`:

```python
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
```

- [ ] **Step 4: Make and run migration**

Run: `./venv/Scripts/python.exe manage.py makemigrations orders`
Expected: `Migrations for 'orders': orders/migrations/0001_initial.py` creating `Order`, `OrderItem`.

- [ ] **Step 5: Run test to verify it passes**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_models -v2`
Expected: PASS (4 tests).

- [ ] **Step 6: Commit**

```bash
git add orders/models.py orders/tests/test_models.py orders/migrations/0001_initial.py
git commit -m "feat(orders): Order and OrderItem models with snapshot fields"
```

---

### Task 3: Address model (accounts)

**Files:**
- Create: `accounts/models.py`
- Create: `accounts/tests/test_address.py`
- Create (generated): `accounts/migrations/000X_address.py`

- [ ] **Step 1: Write the failing test**

Create `accounts/tests/test_address.py`:

```python
from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Address

User = get_user_model()
PW = "Str0ngPass!23"


class AddressModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )

    def _addr(self, **over):
        data = dict(user=self.user, title="Ev", full_name="Ada L", phone="555",
                    line1="Cadde 1", district="Kadıköy", city="İstanbul")
        data.update(over)
        return Address.objects.create(**data)

    def test_first_address_becomes_default(self):
        a = self._addr()
        self.assertTrue(a.is_default)

    def test_new_default_unsets_previous(self):
        a1 = self._addr()
        a2 = self._addr(title="İş", is_default=True)
        a1.refresh_from_db()
        self.assertFalse(a1.is_default)
        self.assertTrue(a2.is_default)

    def test_str(self):
        a = self._addr()
        self.assertEqual(str(a), "Ev · Ada L")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./venv/Scripts/python.exe manage.py test accounts.tests.test_address -v2`
Expected: FAIL — `cannot import name 'Address' from 'accounts.models'`.

- [ ] **Step 3: Write the model**

Create `accounts/models.py`:

```python
from django.conf import settings
from django.db import models


class Address(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Kullanıcı",
        related_name="addresses",
        on_delete=models.CASCADE,
    )
    title = models.CharField("Adres başlığı", max_length=60, help_text="Ev, İş vb.")
    full_name = models.CharField("Ad Soyad", max_length=200)
    phone = models.CharField("Telefon", max_length=30)
    line1 = models.CharField("Adres", max_length=255)
    line2 = models.CharField("Adres (devam)", max_length=255, blank=True)
    district = models.CharField("İlçe", max_length=100)
    city = models.CharField("İl", max_length=100)
    postal_code = models.CharField("Posta kodu", max_length=20, blank=True)
    is_default = models.BooleanField("Varsayılan adres", default=False)
    created_at = models.DateTimeField("Eklenme", auto_now_add=True)

    class Meta:
        verbose_name = "Adres"
        verbose_name_plural = "Adresler"
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        return f"{self.title} · {self.full_name}"

    def save(self, *args, **kwargs):
        # First address for a user is the default automatically.
        if not self.pk and not Address.objects.filter(user=self.user).exists():
            self.is_default = True
        super().save(*args, **kwargs)
        # Only one default per user.
        if self.is_default:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(
                is_default=False
            )
```

- [ ] **Step 4: Make and run migration**

Run: `./venv/Scripts/python.exe manage.py makemigrations accounts`
Expected: creates `accounts/migrations/0001_initial.py` (or next number) with `Address`.

- [ ] **Step 5: Run test to verify it passes**

Run: `./venv/Scripts/python.exe manage.py test accounts.tests.test_address -v2`
Expected: PASS (3 tests).

- [ ] **Step 6: Commit**

```bash
git add accounts/models.py accounts/tests/test_address.py accounts/migrations/
git commit -m "feat(accounts): Address model with single-default normalization"
```

---

### Task 4: Order creation service (atomic stock + snapshots)

**Files:**
- Create: `orders/services.py`
- Create: `orders/tests/test_services.py`

- [ ] **Step 1: Write the failing test**

Create `orders/tests/test_services.py`:

```python
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase

from accounts.models import Address
from cart.cart import Cart
from catalog.models import Product, ProductVariant, Size
from orders.models import Order
from orders.services import (
    OutOfStockError,
    create_order_from_cart,
    shipping_for,
)

User = get_user_model()
PW = "Str0ngPass!23"


def make_cart(items):
    """items: list of (variant, qty) -> a session-backed Cart."""
    request = RequestFactory().get("/")
    SessionMiddleware(lambda r: None).process_request(request)
    request.session.save()
    cart = Cart(request)
    for variant, qty in items:
        cart.add(variant, qty)
    return cart


class ServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )
        self.size = Size.objects.create(name="M", order=1)
        self.product = Product.objects.create(title="Elbise", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=self.product, size=self.size, stock=5, price=Decimal("200.00")
        )

    def test_shipping_free_over_threshold(self):
        self.assertEqual(shipping_for(Decimal("750.00")), Decimal("0.00"))
        self.assertEqual(shipping_for(Decimal("749.99")), Decimal("49.90"))

    def test_creates_order_with_snapshots_and_decrements_stock(self):
        cart = make_cart([(self.variant, 2)])
        order = create_order_from_cart(
            user=self.user, cart=cart, address=self.address,
            payment_method=Order.PaymentMethod.HAVALE, note="kapıya bırak",
        )
        self.assertEqual(order.subtotal, Decimal("400.00"))
        self.assertEqual(order.shipping_cost, Decimal("49.90"))
        self.assertEqual(order.total, Decimal("449.90"))
        self.assertEqual(order.status, Order.Status.PENDING)  # havale -> pending
        self.assertEqual(order.full_name, "Ada L")
        self.assertEqual(order.email, "a@b.com")
        item = order.items.get()
        self.assertEqual(item.product_title, "Elbise")
        self.assertEqual(item.size, "M")
        self.assertEqual(item.unit_price, Decimal("200.00"))
        self.assertEqual(item.line_total, Decimal("400.00"))
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 3)

    def test_kapida_is_confirmed(self):
        cart = make_cart([(self.variant, 1)])
        order = create_order_from_cart(
            user=self.user, cart=cart, address=self.address,
            payment_method=Order.PaymentMethod.KAPIDA,
        )
        self.assertEqual(order.status, Order.Status.CONFIRMED)

    def test_insufficient_stock_raises_and_rolls_back(self):
        cart = make_cart([(self.variant, 5)])
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        with self.assertRaises(OutOfStockError) as ctx:
            create_order_from_cart(
                user=self.user, cart=cart, address=self.address,
                payment_method=Order.PaymentMethod.KAPIDA,
            )
        self.assertEqual(ctx.exception.lines[0].title, "Elbise")
        self.assertEqual(Order.objects.count(), 0)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 1)  # unchanged
```

Note: `make_cart` clamps quantity to current stock at add-time (`Cart.add`). For the rollback test the cart is built while stock is 5 (qty 5 accepted), then stock is lowered to 1 *after* — simulating concurrent depletion, exactly the case the service must catch at submit.

- [ ] **Step 2: Run test to verify it fails**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_services -v2`
Expected: FAIL — `cannot import name 'create_order_from_cart'`.

- [ ] **Step 3: Write the service**

Create `orders/services.py`:

```python
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F

from catalog.models import ProductVariant

from .models import Order, OrderItem


@dataclass
class UnavailableLine:
    title: str
    requested: int
    available: int


class OutOfStockError(Exception):
    """Raised when one or more cart lines exceed available stock at submit time."""

    def __init__(self, lines):
        self.lines = lines
        super().__init__("Yetersiz stok")


def shipping_for(subtotal):
    """Flat fee below the free-shipping threshold, free at or above it."""
    threshold = Decimal(str(settings.FREE_SHIPPING_THRESHOLD))
    if subtotal >= threshold:
        return Decimal("0.00")
    return Decimal(str(settings.SHIPPING_FLAT_FEE))


@transaction.atomic
def create_order_from_cart(*, user, cart, address, payment_method, note=""):
    """Turn a session cart into an Order, locking stock rows for the duration.

    Raises OutOfStockError (rolling back) if any line exceeds available stock.
    """
    variant_ids = [int(k) for k in cart.cart.keys()]
    locked = (
        ProductVariant.objects.select_for_update()
        .filter(id__in=variant_ids)
        .select_related("product", "size", "color")
    )
    locked_map = {v.id: v for v in locked}

    unavailable = []
    line_specs = []  # (variant, qty, unit_price, line_total)
    subtotal = Decimal("0.00")
    for key, item in cart.cart.items():
        variant = locked_map.get(int(key))
        if variant is None:
            continue  # stale cart entry; skip silently
        qty = item["quantity"]
        if variant.stock < qty:
            unavailable.append(
                UnavailableLine(variant.product.title, qty, variant.stock)
            )
            continue
        unit = variant.effective_price
        line_total = unit * qty
        subtotal += line_total
        line_specs.append((variant, qty, unit, line_total))

    if unavailable:
        raise OutOfStockError(unavailable)

    shipping = shipping_for(subtotal)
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
        total=subtotal + shipping,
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
    for variant, qty, unit, line_total in line_specs:
        OrderItem.objects.create(
            order=order,
            variant=variant,
            product_title=variant.product.title,
            size=str(variant.size) if variant.size_id else "",
            color=str(variant.color) if variant.color_id else "",
            unit_price=unit,
            quantity=qty,
            line_total=line_total,
        )
        ProductVariant.objects.filter(pk=variant.pk).update(stock=F("stock") - qty)
    return order
```

- [ ] **Step 4: Run test to verify it passes**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_services -v2`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add orders/services.py orders/tests/test_services.py
git commit -m "feat(orders): atomic create_order_from_cart service with stock locking"
```

---

### Task 5: Address book CRUD (forms, views, urls, templates)

**Files:**
- Modify: `accounts/forms.py` (add `AddressForm`)
- Modify: `accounts/views.py` (add 4 views + imports)
- Modify: `accounts/urls.py` (add 4 routes)
- Create: `templates/accounts/address_list.html`, `templates/accounts/address_form.html`
- Create: `accounts/tests/test_address_views.py`

- [ ] **Step 1: Write the failing test**

Create `accounts/tests/test_address_views.py`:

```python
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address

User = get_user_model()
PW = "Str0ngPass!23"


class AddressViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.other = User.objects.create_user(
            username="z@b.com", email="z@b.com", password=PW
        )
        self.client.force_login(self.user)

    def _form_data(self, **over):
        data = dict(title="Ev", full_name="Ada L", phone="555",
                    line1="Cadde 1", line2="", district="Kadıköy",
                    city="İstanbul", postal_code="34000")
        data.update(over)
        return data

    def test_list_requires_login(self):
        self.client.logout()
        resp = self.client.get(reverse("accounts:address_list"))
        self.assertRedirects(resp, f"/hesap/giris/?next={reverse('accounts:address_list')}")

    def test_create_address(self):
        resp = self.client.post(reverse("accounts:address_create"), self._form_data())
        self.assertRedirects(resp, reverse("accounts:address_list"))
        self.assertEqual(self.user.addresses.count(), 1)

    def test_create_with_next_redirects_back(self):
        url = reverse("accounts:address_create") + "?next=/sepet/odeme/"
        resp = self.client.post(url, self._form_data())
        self.assertRedirects(resp, "/sepet/odeme/", fetch_redirect_response=False)

    def test_edit_own_address(self):
        a = Address.objects.create(user=self.user, **self._form_data())
        resp = self.client.post(
            reverse("accounts:address_edit", args=[a.pk]),
            self._form_data(title="İş"),
        )
        self.assertRedirects(resp, reverse("accounts:address_list"))
        a.refresh_from_db()
        self.assertEqual(a.title, "İş")

    def test_cannot_edit_others_address(self):
        a = Address.objects.create(user=self.other, **self._form_data())
        resp = self.client.get(reverse("accounts:address_edit", args=[a.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_delete_own_address(self):
        a = Address.objects.create(user=self.user, **self._form_data())
        resp = self.client.post(reverse("accounts:address_delete", args=[a.pk]))
        self.assertRedirects(resp, reverse("accounts:address_list"))
        self.assertFalse(Address.objects.filter(pk=a.pk).exists())

    def test_cannot_delete_others_address(self):
        a = Address.objects.create(user=self.other, **self._form_data())
        resp = self.client.post(reverse("accounts:address_delete", args=[a.pk]))
        self.assertEqual(resp.status_code, 404)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./venv/Scripts/python.exe manage.py test accounts.tests.test_address_views -v2`
Expected: FAIL — `NoReverseMatch` for `accounts:address_list`.

- [ ] **Step 3: Add the form**

In `accounts/forms.py`, add at the bottom (and the import at the top):

```python
from .models import Address
```

```python
class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = [
            "title", "full_name", "phone", "line1", "line2",
            "district", "city", "postal_code", "is_default",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": "field", "placeholder": "Ev, İş…"}),
            "full_name": forms.TextInput(attrs={"class": "field"}),
            "phone": forms.TextInput(attrs={"class": "field"}),
            "line1": forms.TextInput(attrs={"class": "field"}),
            "line2": forms.TextInput(attrs={"class": "field"}),
            "district": forms.TextInput(attrs={"class": "field"}),
            "city": forms.TextInput(attrs={"class": "field"}),
            "postal_code": forms.TextInput(attrs={"class": "field"}),
        }
```

- [ ] **Step 4: Add the views**

In `accounts/views.py`, replace the import block at the top with:

```python
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import AddressForm, RegistrationForm
from .models import Address
```

Then append these views after `dashboard`:

```python
@login_required
def address_list(request):
    addresses = request.user.addresses.all()
    return render(request, "accounts/address_list.html", {"addresses": addresses})


@login_required
def address_create(request):
    next_url = request.GET.get("next")
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, "Adres eklendi.")
            return redirect(next_url or "accounts:address_list")
    else:
        form = AddressForm()
    return render(request, "accounts/address_form.html",
                  {"form": form, "title": "Yeni Adres", "next": next_url})


@login_required
def address_edit(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == "POST":
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, "Adres güncellendi.")
            return redirect("accounts:address_list")
    else:
        form = AddressForm(instance=address)
    return render(request, "accounts/address_form.html",
                  {"form": form, "title": "Adresi Düzenle", "next": None})


@login_required
@require_POST
def address_delete(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.delete()
    messages.success(request, "Adres silindi.")
    return redirect("accounts:address_list")
```

- [ ] **Step 5: Add the routes**

In `accounts/urls.py`, add these four paths to `urlpatterns` (place them right after the `path("", views.dashboard, name="dashboard"),` line):

```python
    # --- adres defteri ---
    path("adreslerim/", views.address_list, name="address_list"),
    path("adres/ekle/", views.address_create, name="address_create"),
    path("adres/<int:pk>/duzenle/", views.address_edit, name="address_edit"),
    path("adres/<int:pk>/sil/", views.address_delete, name="address_delete"),
```

- [ ] **Step 6: Create the templates**

Create `templates/accounts/address_list.html`:

```html
{% extends "base.html" %}
{% block title %}Adreslerim · Abruzzo{% endblock %}
{% block content %}
<section class="max-w-3xl mx-auto px-4 sm:px-6 py-12">
  <div class="flex items-center justify-between mb-8">
    <h1 class="text-3xl font-display">Adreslerim</h1>
    <a href="{% url 'accounts:address_create' %}" class="btn btn-dark">Yeni Adres</a>
  </div>

  {% if addresses %}
  <div class="grid sm:grid-cols-2 gap-4">
    {% for a in addresses %}
    <div class="border border-line rounded-lg p-5">
      <div class="flex items-center gap-2 mb-2">
        <h2 class="font-display text-lg">{{ a.title }}</h2>
        {% if a.is_default %}<span class="label text-clay">Varsayılan</span>{% endif %}
      </div>
      <p class="text-ink-soft text-sm leading-relaxed">
        {{ a.full_name }}<br>{{ a.phone }}<br>
        {{ a.line1 }}{% if a.line2 %}, {{ a.line2 }}{% endif %}<br>
        {{ a.district }} / {{ a.city }} {{ a.postal_code }}
      </p>
      <div class="flex gap-4 mt-4">
        <a href="{% url 'accounts:address_edit' a.pk %}" class="label link-underline">Düzenle</a>
        <form method="post" action="{% url 'accounts:address_delete' a.pk %}">
          {% csrf_token %}
          <button class="label link-underline text-clay">Sil</button>
        </form>
      </div>
    </div>
    {% endfor %}
  </div>
  {% else %}
  <div class="border-t border-line py-20 text-center">
    <p class="font-display text-2xl mb-3">Henüz adresin yok</p>
    <p class="text-ink-soft mb-6">Hızlı alışveriş için bir teslimat adresi ekle.</p>
    <a href="{% url 'accounts:address_create' %}" class="btn btn-dark">Adres Ekle</a>
  </div>
  {% endif %}

  <a href="{% url 'accounts:dashboard' %}" class="inline-block label link-underline mt-10">← Hesabım</a>
</section>
{% endblock %}
```

Create `templates/accounts/address_form.html`:

```html
{% extends "base.html" %}
{% block title %}{{ title }} · Abruzzo{% endblock %}
{% block content %}
<section class="max-w-xl mx-auto px-4 sm:px-6 py-12">
  <h1 class="text-3xl font-display mb-8">{{ title }}</h1>
  <form method="post"
        action="{% if next %}?next={{ next|urlencode }}{% endif %}"
        class="flex flex-col gap-5">
    {% csrf_token %}
    {% if form.non_field_errors %}
      <div class="text-clay text-sm">{{ form.non_field_errors }}</div>
    {% endif %}
    {% for field in form %}
      {% if field.name == "is_default" %}
        <label class="flex items-center gap-2">
          {{ field }}<span class="label">{{ field.label }}</span>
        </label>
      {% else %}
        <label class="flex flex-col gap-1.5">
          <span class="label">{{ field.label }}</span>
          {{ field }}
          {% if field.errors %}<span class="text-clay text-sm">{{ field.errors|striptags }}</span>{% endif %}
        </label>
      {% endif %}
    {% endfor %}
    <div class="flex gap-3 mt-2">
      <button type="submit" class="btn btn-dark">Kaydet</button>
      <a href="{% url 'accounts:address_list' %}" class="btn btn-outline">Vazgeç</a>
    </div>
  </form>
</section>
{% endblock %}
```

Note: the form `action` posts to the current URL (empty action keeps `?next=` from the address bar on GET; the explicit `?next=` here re-adds it so the create flow returns to checkout).

- [ ] **Step 7: Run test to verify it passes**

Run: `./venv/Scripts/python.exe manage.py test accounts.tests.test_address_views -v2`
Expected: PASS (7 tests).

- [ ] **Step 8: Commit**

```bash
git add accounts/forms.py accounts/views.py accounts/urls.py accounts/tests/test_address_views.py templates/accounts/address_list.html templates/accounts/address_form.html
git commit -m "feat(accounts): address book CRUD with ownership checks"
```

---

### Task 6: Dashboard cards (Siparişlerim + Adreslerim)

**Files:**
- Modify: `templates/accounts/dashboard.html`

- [ ] **Step 1: Replace the cards grid**

In `templates/accounts/dashboard.html`, replace the `<div class="grid sm:grid-cols-2 gap-4"> … </div>` block (the comment line through its closing `</div>`) with:

```html
  <div class="grid sm:grid-cols-2 gap-4">
    <a href="{% url 'orders:order_list' %}" class="border border-line rounded-lg p-5 hover:border-clay transition">
      <h2 class="font-display text-lg mb-1">Siparişlerim</h2>
      <p class="text-ink-soft text-sm">Geçmiş siparişlerini görüntüle.</p>
    </a>
    <a href="{% url 'accounts:address_list' %}" class="border border-line rounded-lg p-5 hover:border-clay transition">
      <h2 class="font-display text-lg mb-1">Adreslerim</h2>
      <p class="text-ink-soft text-sm">Teslimat adreslerini yönet.</p>
    </a>
    <a href="{% url 'accounts:password_change' %}" class="border border-line rounded-lg p-5 hover:border-clay transition">
      <h2 class="font-display text-lg mb-1">Şifre Değiştir</h2>
      <p class="text-ink-soft text-sm">Hesap şifreni güncelle.</p>
    </a>
    <div class="border border-line rounded-lg p-5">
      <h2 class="font-display text-lg mb-1">Bilgilerim</h2>
      <p class="text-ink-soft text-sm">{{ user.get_full_name }}<br>{{ user.email }}</p>
    </div>
  </div>
```

- [ ] **Step 2: Verify the dashboard renders**

This references `orders:order_list`, defined in Task 8. Defer verification — run `./venv/Scripts/python.exe manage.py check` now (template URLs aren't validated at check time, so this passes) and the dashboard render is exercised by the E2E test in Task 9.
Expected: `System check identified no issues`.

- [ ] **Step 3: Commit**

```bash
git add templates/accounts/dashboard.html
git commit -m "feat(accounts): add Siparişlerim and Adreslerim cards to dashboard"
```

---

### Task 7: Checkout (form, view, url, template, cart button)

**Files:**
- Create: `orders/forms.py`
- Create: `orders/emails.py`
- Create: `orders/views.py` (checkout only in this task; other views added in Task 8/9)
- Create: `orders/urls.py`
- Modify: `config/urls.py`
- Create: `templates/orders/checkout.html`
- Create: `templates/orders/order_confirmation_email.txt`
- Modify: `templates/cart/cart_detail.html`
- Create: `orders/tests/test_checkout.py`

- [ ] **Step 1: Write the failing test**

Create `orders/tests/test_checkout.py`:

```python
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address
from catalog.models import Product, ProductVariant, Size
from orders.models import Order

User = get_user_model()
PW = "Str0ngPass!23"


class CheckoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.size = Size.objects.create(name="M", order=1)
        self.product = Product.objects.create(title="Elbise", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=self.product, size=self.size, stock=5, price=Decimal("200.00")
        )
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )

    def _add_to_cart(self, qty=1):
        self.client.post(reverse("cart:add"),
                         {"variant_id": self.variant.id, "quantity": qty})

    def test_login_required(self):
        resp = self.client.get(reverse("orders:checkout"))
        self.assertRedirects(resp, f"/hesap/giris/?next={reverse('orders:checkout')}")

    def test_empty_cart_redirects_to_cart(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:checkout"))
        self.assertRedirects(resp, reverse("cart:detail"))

    def test_no_address_redirects_to_address_create(self):
        Address.objects.all().delete()
        self.client.force_login(self.user)
        self._add_to_cart()
        resp = self.client.get(reverse("orders:checkout"))
        expected = reverse("accounts:address_create") + f"?next={reverse('orders:checkout')}"
        self.assertRedirects(resp, expected, fetch_redirect_response=False)

    def test_get_renders_checkout(self):
        self.client.force_login(self.user)
        self._add_to_cart()
        resp = self.client.get(reverse("orders:checkout"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Elbise")

    def test_successful_order_clears_cart_and_emails(self):
        self.client.force_login(self.user)
        self._add_to_cart(qty=2)
        resp = self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk,
            "payment_method": Order.PaymentMethod.HAVALE,
            "note": "",
        })
        order = Order.objects.get()
        self.assertRedirects(resp, reverse("orders:confirmation", args=[order.order_number]))
        self.assertEqual(order.items.count(), 1)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 3)
        # cart cleared
        resp2 = self.client.get(reverse("cart:detail"))
        self.assertContains(resp2, "Sepetiniz boş")
        # confirmation email sent
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(order.order_number, mail.outbox[0].subject)

    def test_insufficient_stock_redirects_with_error(self):
        self.client.force_login(self.user)
        self._add_to_cart(qty=5)
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        resp = self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk,
            "payment_method": Order.PaymentMethod.KAPIDA,
            "note": "",
        }, follow=True)
        self.assertEqual(Order.objects.count(), 0)
        self.assertContains(resp, "stok yetersiz")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_checkout -v2`
Expected: FAIL — `NoReverseMatch` for `orders:checkout`.

- [ ] **Step 3: Write the checkout form**

Create `orders/forms.py`:

```python
from django import forms

from accounts.models import Address

from .models import Order


class CheckoutForm(forms.Form):
    address = forms.ModelChoiceField(
        queryset=Address.objects.none(),
        widget=forms.RadioSelect,
        empty_label=None,
        label="Teslimat adresi",
        error_messages={"required": "Lütfen bir teslimat adresi seçin."},
    )
    payment_method = forms.ChoiceField(
        choices=Order.PaymentMethod.choices,
        widget=forms.RadioSelect,
        label="Ödeme yöntemi",
        error_messages={"required": "Lütfen bir ödeme yöntemi seçin."},
    )
    note = forms.CharField(
        required=False,
        label="Sipariş notu",
        widget=forms.Textarea(attrs={
            "class": "field", "rows": 3,
            "placeholder": "Sipariş ile ilgili notunuz (opsiyonel)",
        }),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["address"].queryset = Address.objects.filter(user=user)
```

- [ ] **Step 4: Write the confirmation email helper**

Create `orders/emails.py`:

```python
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string


def send_order_confirmation_email(order):
    subject = f"Abruzzo · Siparişiniz alındı ({order.order_number})"
    body = render_to_string(
        "orders/order_confirmation_email.txt",
        {"order": order, "bank_info": settings.BANK_TRANSFER_INFO},
    )
    send_mail(
        subject, body, settings.DEFAULT_FROM_EMAIL, [order.email], fail_silently=True
    )
```

- [ ] **Step 5: Write the checkout view**

Create `orders/views.py`:

```python
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse

from accounts.models import Address
from cart.cart import Cart

from .emails import send_order_confirmation_email
from .forms import CheckoutForm
from .services import OutOfStockError, create_order_from_cart, shipping_for


@login_required
def checkout(request):
    cart = Cart(request)
    if len(cart) == 0:
        messages.info(request, "Sepetiniz boş.")
        return redirect("cart:detail")
    if not Address.objects.filter(user=request.user).exists():
        messages.info(request, "Devam etmek için bir teslimat adresi ekleyin.")
        return redirect(
            f"{reverse('accounts:address_create')}?next={reverse('orders:checkout')}"
        )

    if request.method == "POST":
        form = CheckoutForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                order = create_order_from_cart(
                    user=request.user,
                    cart=cart,
                    address=form.cleaned_data["address"],
                    payment_method=form.cleaned_data["payment_method"],
                    note=form.cleaned_data["note"],
                )
            except OutOfStockError as exc:
                for line in exc.lines:
                    messages.error(
                        request,
                        f"{line.title}: stok yetersiz "
                        f"(talep {line.requested}, mevcut {line.available}).",
                    )
                return redirect("cart:detail")
            cart.clear()
            send_order_confirmation_email(order)
            return redirect("orders:confirmation", order_number=order.order_number)
    else:
        initial = {}
        default = Address.objects.filter(user=request.user, is_default=True).first()
        if default:
            initial["address"] = default.pk
        form = CheckoutForm(user=request.user, initial=initial)

    subtotal = cart.total
    shipping = shipping_for(subtotal)
    return render(request, "orders/checkout.html", {
        "cart": cart,
        "form": form,
        "subtotal": subtotal,
        "shipping": shipping,
        "total": subtotal + shipping,
    })
```

- [ ] **Step 6: Write the urls**

Create `orders/urls.py`:

```python
from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("sepet/odeme/", views.checkout, name="checkout"),
    path("siparis/tamam/<str:order_number>/", views.order_confirmation, name="confirmation"),
    path("hesap/siparislerim/", views.order_list, name="order_list"),
    path("hesap/siparis/<str:order_number>/", views.order_detail, name="order_detail"),
]
```

Note: `order_confirmation`, `order_list`, `order_detail` are added in Tasks 8–9. To keep this task runnable, add temporary stubs to `orders/views.py` now (they will be fleshed out in later tasks):

```python
@login_required
def order_confirmation(request, order_number):
    from django.shortcuts import get_object_or_404
    from .models import Order
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, "orders/order_confirmation.html",
                  {"order": order, "bank_info": settings.BANK_TRANSFER_INFO})


@login_required
def order_list(request):
    from .models import Order
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    return render(request, "orders/order_list.html", {"orders": orders})


@login_required
def order_detail(request, order_number):
    from django.shortcuts import get_object_or_404
    from .models import Order
    order = get_object_or_404(
        Order.objects.prefetch_related("items"),
        order_number=order_number, user=request.user,
    )
    return render(request, "orders/order_detail.html",
                  {"order": order, "bank_info": settings.BANK_TRANSFER_INFO})
```

These full implementations are confirmed in Tasks 8–9 (the templates they render are created there); for this task only `templates/orders/checkout.html` and the email template are needed.

- [ ] **Step 7: Mount the urls**

In `config/urls.py`, add to `urlpatterns` after the `path("hesap/", include("accounts.urls")),` line:

```python
    path("", include("orders.urls")),
```

- [ ] **Step 8: Write the checkout template**

Create `templates/orders/checkout.html`:

```html
{% extends "base.html" %}
{% load catalog_extras %}
{% block title %}Ödeme · Abruzzo{% endblock %}
{% block content %}
<div class="max-w-8xl mx-auto px-4 sm:px-6 lg:px-10 py-14">
  <h1 class="font-display text-4xl sm:text-5xl mb-10">Ödeme</h1>

  <form method="post" class="grid lg:grid-cols-3 gap-10 lg:gap-16">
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
        <div class="flex flex-col gap-3">
          {% for radio in form.payment_method %}
          <label class="flex gap-3 border border-line p-4 cursor-pointer hover:border-clay transition">
            {{ radio.tag }}
            <span class="text-sm">{{ radio.choice_label }}</span>
          </label>
          {% endfor %}
        </div>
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
        <div class="flex justify-between py-2 text-sm border-b border-line pb-4">
          <span class="text-ink-soft">Kargo</span>
          <span>{% if shipping %}{{ shipping|tl }}{% else %}Ücretsiz{% endif %}</span>
        </div>
        <div class="flex justify-between items-baseline py-4">
          <span class="label">Toplam</span><span class="font-display text-2xl">{{ total|tl }}</span>
        </div>
        <button type="submit" class="btn btn-dark w-full">Siparişi Tamamla</button>
        <a href="{% url 'cart:detail' %}" class="block text-center label link-underline mt-5">Sepete Dön</a>
      </div>
    </aside>
  </form>
</div>
{% endblock %}
```

- [ ] **Step 9: Write the confirmation email template**

Create `templates/orders/order_confirmation_email.txt`:

```text
Merhaba {{ order.full_name }},

Siparişin alındı. Teşekkür ederiz!

Sipariş No: {{ order.order_number }}
Durum: {{ order.get_status_display }}
Ödeme Yöntemi: {{ order.get_payment_method_display }}

Ürünler:
{% for item in order.items.all %}- {{ item.product_title }}{% if item.size %} / {{ item.size }}{% endif %}{% if item.color %} / {{ item.color }}{% endif %} × {{ item.quantity }}  =  {{ item.line_total }} TL
{% endfor %}
Ara Toplam: {{ order.subtotal }} TL
Kargo: {{ order.shipping_cost }} TL
Toplam: {{ order.total }} TL
{% if order.payment_method == "havale" %}
Havale/EFT Bilgileri:
Banka: {{ bank_info.bank_name }}
Hesap: {{ bank_info.account_holder }}
IBAN: {{ bank_info.iban }}
Açıklama kısmına sipariş numaranı ({{ order.order_number }}) yazmayı unutma.
{% endif %}
Teslimat Adresi:
{{ order.line1 }}{% if order.line2 %}, {{ order.line2 }}{% endif %}
{{ order.district }} / {{ order.city }} {{ order.postal_code }}

Abruzzo
```

- [ ] **Step 10: Enable the cart's checkout button**

In `templates/cart/cart_detail.html`, replace the disabled button line:

```html
        <button class="btn btn-dark w-full" disabled>Ödemeye Geç · Yakında</button>
```

with:

```html
        <a href="{% url 'orders:checkout' %}" class="btn btn-dark w-full">Ödemeye Geç</a>
```

- [ ] **Step 11: Run test to verify it passes**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_checkout -v2`
Expected: PASS (6 tests).

- [ ] **Step 12: Commit**

```bash
git add orders/forms.py orders/emails.py orders/views.py orders/urls.py config/urls.py templates/orders/checkout.html templates/orders/order_confirmation_email.txt templates/cart/cart_detail.html orders/tests/test_checkout.py
git commit -m "feat(orders): single-page checkout with atomic order creation + confirmation email"
```

---

### Task 8: Order confirmation page

**Files:**
- Modify: `orders/views.py` (replace the `order_confirmation` stub with the final version — identical body; confirm it is no longer a stub)
- Create: `templates/orders/order_confirmation.html`
- Create: `orders/tests/test_order_views.py` (confirmation portion)

- [ ] **Step 1: Write the failing test**

Create `orders/tests/test_order_views.py`:

```python
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from orders.models import Order

User = get_user_model()
PW = "Str0ngPass!23"


class OrderViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.other = User.objects.create_user(
            username="z@b.com", email="z@b.com", password=PW
        )
        self.order = Order.objects.create(
            user=self.user, payment_method=Order.PaymentMethod.HAVALE,
            subtotal=Decimal("200.00"), shipping_cost=Decimal("49.90"),
            total=Decimal("249.90"), full_name="Ada L", phone="555",
            email="a@b.com", line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )

    def test_confirmation_requires_login(self):
        url = reverse("orders:confirmation", args=[self.order.order_number])
        resp = self.client.get(url)
        self.assertRedirects(resp, f"/hesap/giris/?next={url}")

    def test_confirmation_shows_bank_info_for_havale(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:confirmation", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.order.order_number)
        self.assertContains(resp, "IBAN")

    def test_confirmation_404_for_other_user(self):
        self.client.force_login(self.other)
        resp = self.client.get(reverse("orders:confirmation", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 404)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_order_views -v2`
Expected: FAIL — `TemplateDoesNotExist: orders/order_confirmation.html`.

- [ ] **Step 3: Confirm the view (already added in Task 7 Step 6)**

`order_confirmation` is already its final form in `orders/views.py`. For clarity, move the inline imports to the top of the file (optional cleanup): ensure `from django.shortcuts import get_object_or_404, redirect, render` and `from .models import Order` are at module top, and the body reads:

```python
@login_required
def order_confirmation(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, "orders/order_confirmation.html",
                  {"order": order, "bank_info": settings.BANK_TRANSFER_INFO})
```

- [ ] **Step 4: Write the template**

Create `templates/orders/order_confirmation.html`:

```html
{% extends "base.html" %}
{% load catalog_extras %}
{% block title %}Siparişiniz Alındı · Abruzzo{% endblock %}
{% block content %}
<section class="max-w-2xl mx-auto px-4 sm:px-6 py-16 text-center">
  <p class="label text-clay mb-3">Teşekkürler</p>
  <h1 class="font-display text-4xl mb-2">Siparişiniz Alındı</h1>
  <p class="text-ink-soft mb-10">Sipariş No: <strong>{{ order.order_number }}</strong></p>

  <div class="border border-line rounded-lg p-7 text-left">
    <div class="divide-y divide-line border-b border-line mb-4">
      {% for item in order.items.all %}
      <div class="flex justify-between gap-3 py-3 text-sm">
        <span class="text-ink-soft">{{ item.product_title }}{% if item.size %} / {{ item.size }}{% endif %}{% if item.color %} / {{ item.color }}{% endif %} × {{ item.quantity }}</span>
        <span class="whitespace-nowrap">{{ item.line_total|tl }}</span>
      </div>
      {% endfor %}
    </div>
    <div class="flex justify-between py-1 text-sm"><span class="text-ink-soft">Ara Toplam</span><span>{{ order.subtotal|tl }}</span></div>
    <div class="flex justify-between py-1 text-sm"><span class="text-ink-soft">Kargo</span><span>{% if order.shipping_cost %}{{ order.shipping_cost|tl }}{% else %}Ücretsiz{% endif %}</span></div>
    <div class="flex justify-between items-baseline py-3"><span class="label">Toplam</span><span class="font-display text-2xl">{{ order.total|tl }}</span></div>
  </div>

  {% if order.payment_method == "havale" %}
  <div class="border border-clay/40 bg-clay/5 rounded-lg p-6 mt-6 text-left text-sm">
    <h2 class="font-display text-lg mb-3">Havale / EFT Bilgileri</h2>
    <p class="text-ink-soft leading-relaxed">
      Banka: {{ bank_info.bank_name }}<br>
      Hesap: {{ bank_info.account_holder }}<br>
      IBAN: {{ bank_info.iban }}<br>
      <span class="text-ink">Açıklama:</span> {{ order.order_number }}
    </p>
  </div>
  {% else %}
  <p class="text-ink-soft mt-6 text-sm">Ödemeyi teslimat sırasında kuryeye yapabilirsiniz.</p>
  {% endif %}

  <div class="flex gap-3 justify-center mt-10">
    <a href="{% url 'orders:order_list' %}" class="btn btn-outline">Siparişlerim</a>
    <a href="{% url 'catalog:product_list' %}" class="btn btn-dark">Alışverişe Devam</a>
  </div>
</section>
{% endblock %}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_order_views -v2`
Expected: PASS for the 3 confirmation tests (`order_list`/`order_detail` tests are added in Task 9).

- [ ] **Step 6: Commit**

```bash
git add orders/views.py templates/orders/order_confirmation.html orders/tests/test_order_views.py
git commit -m "feat(orders): order confirmation page with bank transfer details"
```

---

### Task 9: Order list & detail pages

**Files:**
- Modify: `orders/views.py` (confirm `order_list` / `order_detail` final bodies)
- Create: `templates/orders/order_list.html`, `templates/orders/order_detail.html`
- Modify: `orders/tests/test_order_views.py` (append list/detail tests)

- [ ] **Step 1: Append the failing tests**

Add to the `OrderViewTests` class in `orders/tests/test_order_views.py`:

```python
    def test_order_list_shows_only_own_orders(self):
        other_order = Order.objects.create(
            user=self.other, payment_method=Order.PaymentMethod.KAPIDA,
            full_name="Z", phone="1", email="z@b.com",
            line1="x", district="d", city="c",
        )
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:order_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.order.order_number)
        self.assertNotContains(resp, other_order.order_number)

    def test_order_list_requires_login(self):
        resp = self.client.get(reverse("orders:order_list"))
        self.assertRedirects(resp, f"/hesap/giris/?next={reverse('orders:order_list')}")

    def test_order_detail_own(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:order_detail", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.order.order_number)

    def test_order_detail_404_for_other_user(self):
        self.client.force_login(self.other)
        resp = self.client.get(reverse("orders:order_detail", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 404)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_order_views -v2`
Expected: FAIL — `TemplateDoesNotExist: orders/order_list.html`.

- [ ] **Step 3: Confirm the views (already added as Task 7 stubs)**

Verify `order_list` and `order_detail` in `orders/views.py` match (clean up inline imports to module top if desired):

```python
@login_required
def order_list(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    return render(request, "orders/order_list.html", {"orders": orders})


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items"),
        order_number=order_number, user=request.user,
    )
    return render(request, "orders/order_detail.html",
                  {"order": order, "bank_info": settings.BANK_TRANSFER_INFO})
```

- [ ] **Step 4: Write the list template**

Create `templates/orders/order_list.html`:

```html
{% extends "base.html" %}
{% load catalog_extras %}
{% block title %}Siparişlerim · Abruzzo{% endblock %}
{% block content %}
<section class="max-w-3xl mx-auto px-4 sm:px-6 py-12">
  <h1 class="text-3xl font-display mb-8">Siparişlerim</h1>

  {% if orders %}
  <div class="flex flex-col gap-4">
    {% for order in orders %}
    <a href="{% url 'orders:order_detail' order.order_number %}"
       class="border border-line rounded-lg p-5 hover:border-clay transition flex justify-between items-center gap-4">
      <div>
        <div class="font-display text-lg">{{ order.order_number }}</div>
        <div class="text-ink-soft text-sm">{{ order.created_at|date:"d.m.Y" }} · {{ order.get_status_display }}</div>
      </div>
      <div class="text-right">
        <div class="whitespace-nowrap">{{ order.total|tl }}</div>
        <div class="label">{{ order.items.count }} ürün</div>
      </div>
    </a>
    {% endfor %}
  </div>
  {% else %}
  <div class="border-t border-line py-20 text-center">
    <p class="font-display text-2xl mb-3">Henüz siparişin yok</p>
    <a href="{% url 'catalog:product_list' %}" class="btn btn-dark mt-2">Alışverişe Başla</a>
  </div>
  {% endif %}

  <a href="{% url 'accounts:dashboard' %}" class="inline-block label link-underline mt-10">← Hesabım</a>
</section>
{% endblock %}
```

- [ ] **Step 5: Write the detail template**

Create `templates/orders/order_detail.html`:

```html
{% extends "base.html" %}
{% load catalog_extras %}
{% block title %}{{ order.order_number }} · Abruzzo{% endblock %}
{% block content %}
<section class="max-w-2xl mx-auto px-4 sm:px-6 py-12">
  <div class="flex items-center justify-between mb-2">
    <h1 class="text-3xl font-display">{{ order.order_number }}</h1>
    <span class="label text-clay">{{ order.get_status_display }}</span>
  </div>
  <p class="text-ink-soft mb-8">{{ order.created_at|date:"d F Y, H:i" }} · {{ order.get_payment_method_display }}</p>

  <div class="border border-line rounded-lg p-7">
    <div class="divide-y divide-line border-b border-line mb-4">
      {% for item in order.items.all %}
      <div class="flex justify-between gap-3 py-3 text-sm">
        <span class="text-ink-soft">{{ item.product_title }}{% if item.size %} / {{ item.size }}{% endif %}{% if item.color %} / {{ item.color }}{% endif %} × {{ item.quantity }}</span>
        <span class="whitespace-nowrap">{{ item.line_total|tl }}</span>
      </div>
      {% endfor %}
    </div>
    <div class="flex justify-between py-1 text-sm"><span class="text-ink-soft">Ara Toplam</span><span>{{ order.subtotal|tl }}</span></div>
    <div class="flex justify-between py-1 text-sm"><span class="text-ink-soft">Kargo</span><span>{% if order.shipping_cost %}{{ order.shipping_cost|tl }}{% else %}Ücretsiz{% endif %}</span></div>
    <div class="flex justify-between items-baseline py-3"><span class="label">Toplam</span><span class="font-display text-2xl">{{ order.total|tl }}</span></div>
  </div>

  <div class="border border-line rounded-lg p-6 mt-4 text-sm">
    <h2 class="font-display text-lg mb-2">Teslimat Adresi</h2>
    <p class="text-ink-soft leading-relaxed">
      {{ order.full_name }}<br>{{ order.phone }}<br>
      {{ order.line1 }}{% if order.line2 %}, {{ order.line2 }}{% endif %}<br>
      {{ order.district }} / {{ order.city }} {{ order.postal_code }}
    </p>
    {% if order.note %}<p class="mt-3"><span class="label">Not:</span> {{ order.note }}</p>{% endif %}
  </div>

  {% if order.payment_method == "havale" and order.status == "pending" %}
  <div class="border border-clay/40 bg-clay/5 rounded-lg p-6 mt-4 text-sm">
    <h2 class="font-display text-lg mb-2">Havale / EFT Bilgileri</h2>
    <p class="text-ink-soft leading-relaxed">
      Banka: {{ bank_info.bank_name }}<br>Hesap: {{ bank_info.account_holder }}<br>
      IBAN: {{ bank_info.iban }}<br><span class="text-ink">Açıklama:</span> {{ order.order_number }}
    </p>
  </div>
  {% endif %}

  <a href="{% url 'orders:order_list' %}" class="inline-block label link-underline mt-10">← Siparişlerim</a>
</section>
{% endblock %}
```

- [ ] **Step 6: Run test to verify it passes**

Run: `./venv/Scripts/python.exe manage.py test orders.tests.test_order_views -v2`
Expected: PASS (7 tests total).

- [ ] **Step 7: Commit**

```bash
git add orders/views.py templates/orders/order_list.html templates/orders/order_detail.html orders/tests/test_order_views.py
git commit -m "feat(orders): Siparişlerim list and order detail pages with ownership 404"
```

---

### Task 10: Admin registration

**Files:**
- Create: `orders/admin.py`
- Modify: `accounts/admin.py`

- [ ] **Step 1: Register Order with an OrderItem inline**

Create `orders/admin.py`:

```python
from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_title", "size", "color", "unit_price", "quantity", "line_total")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "user", "status", "payment_method", "total", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("order_number", "full_name", "email", "phone")
    readonly_fields = ("order_number", "subtotal", "shipping_cost", "total", "created_at", "updated_at")
    inlines = [OrderItemInline]
    date_hierarchy = "created_at"
```

- [ ] **Step 2: Register Address**

Check whether `accounts/admin.py` exists. If not, create it; if it exists, add to it:

```python
from django.contrib import admin

from .models import Address


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "full_name", "city", "is_default")
    list_filter = ("is_default", "city")
    search_fields = ("full_name", "phone", "user__email")
```

- [ ] **Step 3: Verify admin loads**

Run: `./venv/Scripts/python.exe manage.py check`
Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 4: Commit**

```bash
git add orders/admin.py accounts/admin.py
git commit -m "feat(orders,accounts): admin for Order/OrderItem and Address"
```

---

### Task 11: Full Django suite + Playwright E2E

**Files:**
- Create: `tests/checkout.spec.ts`

- [ ] **Step 1: Run the full Django suite**

Run: `./venv/Scripts/python.exe manage.py test -v2`
Expected: all tests pass (the prior 67 + the new ~31 orders/accounts tests). If any fail, fix before continuing.

- [ ] **Step 2: Write the E2E spec**

Create `tests/checkout.spec.ts`:

```ts
import { test, expect } from '@playwright/test';

// Membership-gated checkout, end to end. Data-independent: creates its own
// user and relies on at least one in-stock product existing in the seed/db.
test.describe('Checkout (üyelik → adres → sipariş)', () => {
  test('kayıt → adres ekle → sepete ekle → ödeme → onay', async ({ page }) => {
    const email = `e2e_${Date.now()}@example.com`;
    const pw = 'Str0ngPass!23';

    // register (auto-login)
    await page.goto('/hesap/kayit/');
    await page.fill('input[name="first_name"]', 'E2E');
    await page.fill('input[name="last_name"]', 'Checkout');
    await page.fill('input[name="email"]', email);
    await page.fill('input[name="password1"]', pw);
    await page.fill('input[name="password2"]', pw);
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(/\/hesap\/$/);

    // add an address
    await page.goto('/hesap/adres/ekle/');
    await page.fill('input[name="title"]', 'Ev');
    await page.fill('input[name="full_name"]', 'E2E Checkout');
    await page.fill('input[name="phone"]', '5550001122');
    await page.fill('input[name="line1"]', 'Test Caddesi 1');
    await page.fill('input[name="district"]', 'Kadıköy');
    await page.fill('input[name="city"]', 'İstanbul');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(/\/hesap\/adreslerim\/$/);

    // pick the first product and add an in-stock variant to the cart
    await page.goto('/');
    const productHref = await page.locator('a[href*="/urun/"]').first().getAttribute('href');
    await page.goto(productHref!);
    // select first size option if a size picker exists, then add to cart
    const sizeBtn = page.locator('[name="variant_id"]').first();
    await sizeBtn.waitFor();
    await page.locator('button:has-text("Sepete Ekle"), button[type="submit"]:has-text("Sepete")').first().click();

    // go to checkout
    await page.goto('/sepet/odeme/');
    await expect(page.locator('h1')).toContainText('Ödeme');
    // address radio is preselected (default); choose havale and submit
    await page.locator('input[name="payment_method"][value="havale"]').check();
    await page.click('button[type="submit"]:has-text("Siparişi Tamamla")');

    // confirmation
    await expect(page).toHaveURL(/\/siparis\/tamam\//);
    await expect(page.locator('h1')).toContainText('Siparişiniz Alındı');
    await expect(page.locator('body')).toContainText('IBAN');
  });

  test('giriş kapısı: ödeme sayfası girişe yönlendirir', async ({ page }) => {
    await page.goto('/sepet/odeme/');
    await expect(page).toHaveURL(/\/hesap\/giris\/\?next=/);
  });
});
```

Note: the product detail "add to cart" markup may differ. Before running, open one product page and confirm the add-to-cart control's text/selector; adjust the `.click(...)` selector in the spec to match the real button. The variant selection UI (size/color) may require choosing an option first — inspect `templates/catalog/` (product detail) and mirror what the existing flow needs. Keep the test data-independent (no hardcoded slugs).

- [ ] **Step 3: Run the E2E suite (single worker — project rule)**

Ensure the dev server is fresh (restart `runserver` if it predates these changes — stale servers 404 on new routes). Run:

`npx playwright test tests/checkout.spec.ts --workers=1`

Expected: 2 passed (chromium). If the add-to-cart selector fails, inspect the product template and fix the selector, then re-run. `--workers=1` is mandatory (heavy live DB + parallel workers time out — see project memory).

- [ ] **Step 4: Commit**

```bash
git add tests/checkout.spec.ts
git commit -m "test(e2e): end-to-end checkout flow (register, address, order)"
```

- [ ] **Step 5: Finish the branch**

**REQUIRED SUB-SKILL:** Use superpowers:finishing-a-development-branch — verify the full suite passes, then present merge/PR options.

---

## Self-Review

**1. Spec coverage:**
- Üyelik kapısı (`@login_required` checkout) → Task 7 (`test_login_required`). ✓
- `Order`/`OrderItem` snapshot → Task 2. ✓
- Atomik stok düşme + `select_for_update` + rollback → Task 4. ✓
- Havale→pending / Kapıda→confirmed → Task 4 (`test_kapida_is_confirmed`, havale assertion). ✓
- Adres defteri CRUD + tek default → Tasks 3 & 5. ✓
- Tek sayfa 2 kolon checkout → Task 7 template. ✓
- Boş sepet / yetersiz stok / adres yok hata yolları → Task 7 tests. ✓
- Sipariş onay sayfası + e-posta (havale banka bilgisi) → Tasks 7 & 8. ✓
- Siparişlerim liste + detay, sahiplik 404 → Task 9. ✓
- Hesabım kartları → Task 6. ✓
- Kargo: flat fee + free threshold → Task 4 (`shipping_for`). ✓
- Ayarlar (LOGIN_URL vb. zaten Plan 1'de; shipping/bank) → Task 1. ✓
- E2E uçtan uca → Task 11. ✓
- **Kapsam dışı (doğru şekilde atlandı):** Favori senkronu = Plan 3; gerçek kart ödemesi = Dilim 2; kupon, iade, kargo takip. ✓

**2. Placeholder scan:** No "TBD"/"add validation"/"handle edge cases" — every code/step shows full content. The only forward references (`order_confirmation`/`order_list`/`order_detail` used in Task 7 urls) are resolved by adding working stubs in Task 7 Step 6, fleshed out in Tasks 8–9. ✓

**3. Type/name consistency:**
- `Order.PaymentMethod.HAVALE`/`KAPIDA`, `Order.Status.PENDING`/`CONFIRMED` — used identically in service, view, tests, templates (`"havale"` string in template comparisons matches the choice value). ✓
- `create_order_from_cart(*, user, cart, address, payment_method, note="")` — same signature in service def and both call sites (test + view). ✓
- `OutOfStockError.lines` is a list of `UnavailableLine(title, requested, available)` — view reads `line.title/requested/available`; test reads `lines[0].title`. ✓
- URL names: `orders:checkout`, `orders:confirmation`, `orders:order_list`, `orders:order_detail`; `accounts:address_list/address_create/address_edit/address_delete` — consistent across urls, views, templates, tests. ✓
- `shipping_for(subtotal)` returns `Decimal`; settings store floats converted via `Decimal(str(...))`. ✓

> **Revizyon R1 (2026-06-01):** kapida odeme farki + e-posta loglama. Bkz. 2026-06-01-plan2-R1-kapida-email.md
