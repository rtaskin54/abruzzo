from catalog.models import ProductVariant

from .pricing import price_cart
from .signals import before_pricing

CART_SESSION_KEY = "cart"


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

    def quantities(self):
        """{variant_id: adet}, sepete eklenme sırasıyla."""
        return {int(key): item["quantity"] for key, item in self.cart.items()}

    def priced(self):
        """Sepetin fiyatı (cart.pricing.price_cart). Satıştan kalkan satırlar session'dan
        silinir ve yalnızca bu çağrının sonucunda (removed_titles) bir kez görünür.
        Önce cart.signals.before_pricing gönderilir (stok rezervasyonlarını bırakanlar için)."""
        quantities = self.quantities()
        before_pricing.send(sender=type(self))
        variants = ProductVariant.objects.filter(
            id__in=quantities
        ).select_related("product", "size", "color")
        priced = price_cart(quantities, {v.id: v for v in variants})
        for variant_id in priced.removed:
            del self.cart[str(variant_id)]
        if priced.removed:
            self.save()
        return priced

    def __len__(self):
        return sum(item["quantity"] for item in self.cart.values())
