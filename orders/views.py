import logging
from dataclasses import dataclass

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from accounts.models import Address
from core.pricing import PriceBreakdown
from cart.cart import Cart

from .emails import send_order_confirmation_email
from .forms import CheckoutForm
from .models import Order
from .payment_methods import policy_for
from . import iyzico, status
from .services import (
    CartNotOrderable,
    PaymentOutcome,
    create_order_from_cart,
    release_abandoned_card_orders,
    settle_card_payment,
)

logger = logging.getLogger(__name__)

# Sonuç sayfası sepeti yalnızca bu oturumda az önce verilen sipariş için boşaltır.
# Sipariş oluşunca _after_order_created bu anahtara sipariş numarasını yazar.
CHECKOUT_ORDER_SESSION_KEY = "checkout_order"


@dataclass(frozen=True)
class PaymentOption:
    """Ödeme sayfasındaki bir yöntem: radyo değeri, etiket, Tutar dökümü, açıklama parçası."""

    value: str
    label: str
    breakdown: PriceBreakdown
    note_template: str  # yöntemin kısa açıklaması (payment_methods.PaymentPolicy)


def payment_options(form, priced):
    """Formdaki her ödeme yöntemi için sepetin o yöntemle Tutar dökümü."""
    options = []
    for value, label in form.fields["payment_method"].choices:
        policy = policy_for(value)
        options.append(PaymentOption(
            value, label, priced.breakdown_for(policy.extra_fee), policy.note_template))
    return options


def _after_order_created(request, order):
    """Sipariş oluştuktan sonra Alıcı'yı nereye götüreceğimizi seçer.

    Havale/Kapıda: e-posta + sonuç sayfası. Kart: iyzico ödeme sayfasına tam
    sayfa yönlendirme (e-posta ödeme onaylanınca callback'te gider). Sepet burada
    DEĞİL, sonuç sayfasında boşaltılır.
    """
    if order.payment_policy.pays_online:
        return _start_card_payment(request, order)
    request.session[CHECKOUT_ORDER_SESSION_KEY] = order.order_number
    send_order_confirmation_email(order)
    return redirect("orders:confirmation", order_number=order.order_number)


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


def _start_card_payment(request, order):
    """iyzico Checkout Form'u başlatır; başlatılamazsa siparişi iptal edip stoğu iade eder."""
    try:
        session = iyzico.initialize(
            order,
            callback_url=request.build_absolute_uri(settings.IYZICO_CALLBACK_PATH),
            buyer_ip=_client_ip(request),
        )
    except iyzico.IyzicoError as exc:
        logger.warning("iyzico initialize başarısız (%s): %s %s", order.order_number, exc.code, exc)
        status.cancel(order)
        messages.error(
            request,
            "Kart ödemesi şu anda başlatılamadı. Lütfen tekrar deneyin ya da başka "
            "bir ödeme yöntemi seçin.",
        )
        return redirect("orders:checkout")
    order.iyzico_token = session.token
    order.save(update_fields=["iyzico_token", "updated_at"])
    request.session[CHECKOUT_ORDER_SESSION_KEY] = order.order_number
    return redirect(session.payment_page_url)


@login_required
def checkout(request):
    cart = Cart(request)
    if len(cart) == 0:
        messages.info(request, "Sepetiniz boş.")
        return redirect("cart:detail")
    if request.method == "POST":
        # Yarım kalmış kart ödemelerinin rezerve ettiği stok, sepet hesaplanmadan önce
        # serbest kalsın (yoksa o stok yetmiyor sayılır).
        release_abandoned_card_orders()
    priced = cart.priced()
    if priced.removed or not priced.orderable:
        # Sepet sayfası neyin değiştiğini gösterir; kalkan satırlar session'dan az önce
        # silindiği için onların uyarısı buradan gider.
        for title in priced.removed_titles:
            messages.warning(request, f"{title} artık satışta değil, sepetinizden çıkarıldı.")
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
            except CartNotOrderable:
                messages.warning(
                    request, "Sepetinizde bir değişiklik oldu. Lütfen sepetinizi kontrol edin.")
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

    return render(request, "orders/checkout.html", {
        "priced": priced,
        "form": form,
        "payment_options": payment_options(form, priced),
        "selected_method": form["payment_method"].value() or Order.PaymentMethod.HAVALE,
        "selected_address": str(form["address"].value() or ""),
    })


def _settle_checkout_cart(request, order):
    """Sonuç sayfasında, bu oturumda az önce verilen sipariş için sepeti sonuçlandırır.

    Havale/Kapıda: iptal edilmemişse sepet boşalır. Kart: yalnızca ödeme onaylandıysa
    (CONFIRMED) boşalır. Sonucu belli olmayan (PENDING: iyzico'ya ulaşılamadı, fraud
    incelemesi, doğrulanamadı) kart siparişinde sepet ve oturum anahtarı durur; sayfa
    onaydan sonra yeniden açılınca sepet boşalır. İptalde sepet korunur.
    """
    if request.session.get(CHECKOUT_ORDER_SESSION_KEY) != order.order_number:
        return
    if order.awaiting_online_payment:
        return
    del request.session[CHECKOUT_ORDER_SESSION_KEY]
    if not order.is_cancelled:
        Cart(request).clear()


@login_required
def order_confirmation(request, order_number):
    """Ödeme sonucu sayfası. Sepeti _settle_checkout_cart kurallarıyla boşaltır."""
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    _settle_checkout_cart(request, order)
    return render(request, "orders/order_confirmation.html",
                  {"order": order, "bank_info": settings.BANK_TRANSFER_INFO})


@login_required
def order_list(request):
    release_abandoned_card_orders()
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


@csrf_exempt
@require_POST
def iyzico_callback(request):
    """iyzico ödeme sayfasından dönen Alıcı'nın tarayıcısı buraya POST eder.

    Çapraz-site POST'tur: CSRF token'ı ve oturum çerezi yoktur, bu yüzden sipariş
    token ile bulunur. Sonuç her zaman retrieve ile sunucudan sorgulanır (POST
    gövdesine güvenilmez). Her durumda 303 ile GET sonuç sayfasına dönülür; sepet
    orada (oturumla) temizlenir.
    """
    token = request.POST.get("token", "")
    order = Order.objects.filter(iyzico_token=token).first() if token else None
    if order is None:
        return _see_other(reverse("cart:detail"))
    try:
        outcome = settle_card_payment(order)
    except iyzico.IyzicoError as exc:
        # Sipariş PENDING kalır; tembel temizlik daha sonra yeniden sorgular.
        logger.warning("iyzico retrieve başarısız (%s): %s", order.order_number, exc)
        outcome = PaymentOutcome.UNCHANGED
    if outcome == PaymentOutcome.CONFIRMED:
        send_order_confirmation_email(order)
    return _see_other(reverse("orders:confirmation", args=[order.order_number]))


def _see_other(url):
    response = HttpResponseRedirect(url)
    response.status_code = 303
    return response
