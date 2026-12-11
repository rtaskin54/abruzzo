from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from accounts.models import Address
from cart.cart import Cart

from .emails import send_order_confirmation_email
from .forms import CheckoutForm
from .models import Order
from .services import OutOfStockError, cod_fee_for, create_order_from_cart

# Sonuç sayfası sepeti yalnızca bu oturumda az önce verilen sipariş için boşaltır.
# Sipariş oluşunca _after_order_created bu anahtara sipariş numarasını yazar.
CHECKOUT_ORDER_SESSION_KEY = "checkout_order"


@dataclass(frozen=True)
class PaymentOption:
    """Ödeme sayfasındaki bir yöntem: radyo değeri, etiket, ek ücret, genel toplam."""

    value: str
    label: str
    fee: Decimal
    total: Decimal

    @property
    def note_template(self):
        # Her yöntemin kısa açıklaması ayrı bir parçadadır: yeni yöntem = yeni parça.
        return f"orders/_payment_note_{self.value}.html"


def payment_options(form, summary):
    """Formdaki her ödeme yöntemi için ek ücreti ve genel toplamı hesaplar."""
    return [
        PaymentOption(value, label, cod_fee_for(value), summary.total + cod_fee_for(value))
        for value, label in form.fields["payment_method"].choices
    ]


def _after_order_created(request, order):
    """Sipariş oluştuktan sonra Alıcı'yı nereye götüreceğimizi seçer.

    Havale/Kapıda: e-posta + sonuç sayfası. Yeni bir yöntem (Kart → iyzico)
    burada kendi yönlendirmesini döndürür. Sepet burada DEĞİL, sonuç sayfasında
    boşaltılır.
    """
    request.session[CHECKOUT_ORDER_SESSION_KEY] = order.order_number
    send_order_confirmation_email(order)
    return redirect("orders:confirmation", order_number=order.order_number)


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
                        f"(talep {line.requested}, mevcut {line.available}). "
                        "Lütfen sepetinizi güncelleyin.",
                    )
                return redirect("cart:detail")
            return _after_order_created(request, order)
    else:
        initial = {"payment_method": Order.PaymentMethod.HAVALE}
        default = (
            Address.objects.filter(user=request.user, is_default=True).first()
            or Address.objects.filter(user=request.user).first()
        )
        initial["address"] = default.pk
        form = CheckoutForm(user=request.user, initial=initial)

    summary = cart.summary
    return render(request, "orders/checkout.html", {
        "cart": cart,
        "form": form,
        "summary": summary,
        "payment_options": payment_options(form, summary),
        "selected_method": form["payment_method"].value() or Order.PaymentMethod.HAVALE,
        "selected_address": str(form["address"].value() or ""),
    })


@login_required
def order_confirmation(request, order_number):
    """Ödeme sonucu sayfası. Az önce verilen sipariş iptal edilmemişse sepeti boşaltır."""
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    if request.session.get(CHECKOUT_ORDER_SESSION_KEY) == order.order_number:
        del request.session[CHECKOUT_ORDER_SESSION_KEY]
        if order.status != Order.Status.CANCELLED:
            Cart(request).clear()
    return render(request, "orders/order_confirmation.html",
                  {"order": order, "bank_info": settings.BANK_TRANSFER_INFO})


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
