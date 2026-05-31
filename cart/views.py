from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.models import ProductVariant

from .cart import Cart


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def cart_detail(request):
    return render(request, "cart/cart_detail.html", {"cart": Cart(request)})


@require_POST
def cart_add(request):
    cart = Cart(request)
    variant = get_object_or_404(
        ProductVariant, id=request.POST.get("variant_id"), is_active=True
    )
    cart.add(variant, _int(request.POST.get("quantity"), 1))
    if request.htmx:
        response = render(request, "cart/_cart_contents.html", {"cart": cart})
        response["HX-Trigger"] = "cart-open"
        return response
    return redirect("cart:detail")


@require_POST
def cart_update(request):
    cart = Cart(request)
    variant = get_object_or_404(ProductVariant, id=request.POST.get("variant_id"))
    cart.set_quantity(variant, _int(request.POST.get("quantity"), 0))
    if request.htmx:
        return render(request, "cart/_cart_contents.html", {"cart": cart})
    return redirect("cart:detail")


@require_POST
def cart_remove(request):
    cart = Cart(request)
    variant = get_object_or_404(ProductVariant, id=request.POST.get("variant_id"))
    cart.remove(variant)
    if request.htmx:
        return render(request, "cart/_cart_contents.html", {"cart": cart})
    return redirect("cart:detail")
