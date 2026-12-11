from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

from catalog.models import ProductVariant
from orders.services import shipping_for

CART_SESSION_KEY = "cart"


@dataclass(frozen=True)
class CartSummary:
    subtotal: Decimal
    shipping: Decimal
    total: Decimal
    free_shipping_remaining: Decimal


class Cart:
    """A session-backed shopping cart.

    The cart stores ``{variant_id: {"quantity": n}}`` in the session. Quantities
    are clamped to available stock on every mutation.
    """

    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(CART_SESSION_KEY)
        if cart is None:
            cart = self.session[CART_SESSION_KEY] = {}
        self.cart = cart

    def save(self):
        self.session.modified = True

    def add(self, variant, quantity=1, replace=False):
        key = str(variant.id)
        current = self.cart.get(key, {}).get("quantity", 0)
        new_qty = quantity if replace else current + quantity
        new_qty = max(1, min(new_qty, variant.stock)) if variant.stock else 0
        if new_qty <= 0:
            self.remove(variant)
            return
        self.cart[key] = {"quantity": new_qty}
        self.save()

    def set_quantity(self, variant, quantity):
        if quantity <= 0:
            self.remove(variant)
        else:
            self.add(variant, quantity, replace=True)

    def remove(self, variant):
        key = str(variant.id)
        if key in self.cart:
            del self.cart[key]
            self.save()

    def clear(self):
        self.session[CART_SESSION_KEY] = {}
        self.save()

    def _variant_map(self):
        variants = ProductVariant.objects.filter(
            id__in=self.cart.keys()
        ).select_related("product", "size", "color")
        return {str(v.id): v for v in variants}

    def __iter__(self):
        variant_map = self._variant_map()
        stale = [k for k in list(self.cart) if k not in variant_map]
        for k in stale:
            del self.cart[k]
        if stale:
            self.save()
        for key, item in self.cart.items():
            variant = variant_map[key]
            quantity = item["quantity"]
            yield {
                "variant": variant,
                "product": variant.product,
                "quantity": quantity,
                "unit_price": variant.effective_price,
                "line_total": variant.effective_price * quantity,
            }

    def __len__(self):
        return sum(item["quantity"] for item in self.cart.values())

    @property
    def total(self):
        return sum((row["line_total"] for row in self), Decimal("0.00"))

    @property
    def summary(self):
        """Ara toplam, kargo, genel toplam ve ücretsiz kargoya kalan tutar.

        Ödeme yöntemine bağlı ek ücretler (Kapıda) burada yoktur; onlar
        ödeme sayfasında eklenir.
        """
        subtotal = self.total
        shipping = shipping_for(subtotal)
        threshold = Decimal(str(settings.FREE_SHIPPING_THRESHOLD))
        return CartSummary(
            subtotal=subtotal,
            shipping=shipping,
            total=subtotal + shipping,
            free_shipping_remaining=max(threshold - subtotal, Decimal("0.00")),
        )
