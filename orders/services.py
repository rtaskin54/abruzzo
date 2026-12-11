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


def cod_fee_for(payment_method):
    """Kapıda ödemede yapılandırılabilir hizmet farkı; diğer yöntemlerde 0."""
    if payment_method == Order.PaymentMethod.KAPIDA:
        return Decimal(str(settings.COD_FEE))
    return Decimal("0.00")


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
    cod_fee = cod_fee_for(payment_method)
    # Havale ve Kart ödeme gelene kadar bekler; Kart'ta stok böylece rezerve edilir.
    status = (
        Order.Status.PENDING
        if payment_method in (Order.PaymentMethod.HAVALE, Order.PaymentMethod.KART)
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


@transaction.atomic
def cancel_order(order):
    """Bekleyen siparişi iptal eder ve her kalemin stoğunu atomik olarak iade eder.

    Satırı kilitleyip durumu veritabanından yeniden okur: sipariş PENDING değilse
    (zaten iptal ya da onaylanmış) hiçbir şey yapmaz, stok iki kez iade edilmez.
    Siparişi iptal ettiyse True döner.
    """
    locked = Order.objects.select_for_update().get(pk=order.pk)
    if locked.status != Order.Status.PENDING:
        return False
    for item in locked.items.all():
        if item.variant_id:
            ProductVariant.objects.filter(pk=item.variant_id).update(
                stock=F("stock") + item.quantity
            )
    locked.status = Order.Status.CANCELLED
    locked.save(update_fields=["status", "updated_at"])
    order.status = locked.status
    return True
