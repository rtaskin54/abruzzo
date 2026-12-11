from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.models import ProductVariant
from catalog.sizes import is_standard_size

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
    """Ürün detayındaki "Sepete ekle" (#36).

    HTMX: üstte gösterilecek bildirimi ve başlıktaki sepet sayacını
    (`#cart-count`, hx-swap-oob) döner. Beden seçilmemişse ya da beden
    tükenmişse sepete dokunmaz, bildirimde uyarı döner (200, HTMX 4xx'i swap etmez).
    HTMX yoksa sepet sayfasına (ya da hata mesajıyla ürüne) yönlendirir.
    """
    cart = Cart(request)
    variant_id = _int(request.POST.get("variant_id"), None)
    variant = (
        ProductVariant.objects.select_related("product", "size")
        .filter(id=variant_id, is_active=True, product__is_active=True)
        .first()
    )
    if variant is None:
        error = "Lütfen beden seçin."
    elif not variant.in_stock:
        error = "Bu beden tükendi."
    else:
        error = None
        cart.add(variant, _int(request.POST.get("quantity"), 1))

    if request.htmx:
        return render(
            request,
            "cart/_add_toast.html",
            {
                "cart": cart,
                "variant": variant,
                "error": error,
                "size_label": (
                    variant.size.name
                    if variant and variant.size_id and not is_standard_size(variant.size.name)
                    else ""
                ),
            },
        )
    if error:
        messages.error(request, error)
        if variant is not None:
            return redirect(variant.product.get_absolute_url())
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
