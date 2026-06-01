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
        "cod_fee": settings.COD_FEE,
        "total": subtotal + shipping,  # havale bazı; kapıda Alpine ile +COD_FEE
    })


@login_required
def order_confirmation(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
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
