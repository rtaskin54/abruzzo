import json

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.db.models.functions import Abs
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from .filters import ProductFilter
from .models import Category, Color, Favorite, Product, Size
from .sizes import sort_variants_by_size

# slug -> (order_by field, human label)
SORT_OPTIONS = {
    "yeni": ("-created_at", "En Yeni"),
    "fiyat-artan": ("base_price", "Fiyat (Düşükten Yükseğe)"),
    "fiyat-azalan": ("-base_price", "Fiyat (Yüksekten Düşüğe)"),
    "isim": ("title", "İsim (A-Z)"),
}
PER_PAGE = 12


def _base_qs():
    return (
        Product.objects.filter(is_active=True)
        .select_related("category")
        .prefetch_related("images", "variants")
    )


def _related_products(product, limit=8):
    """Similar products for the PDP: same category, closest price, with
    in-stock + photographed items surfaced first.

    Takes a price-proximity shortlist in one query, then re-orders it in
    Python using the prefetched variants/images (so no extra queries), keeping
    the price order stable within each tier.
    """
    if not product.category_id:
        return []
    shortlist = list(
        _base_qs()
        .filter(category_id=product.category_id)
        .exclude(pk=product.pk)
        .annotate(price_gap=Abs(F("base_price") - product.base_price))
        .order_by("price_gap")[: limit * 3]
    )
    shortlist.sort(
        key=lambda p: (
            0 if any(v.is_active and v.stock > 0 for v in p.variants.all()) else 1,
            0 if p.images.all() else 1,
        )
    )
    return shortlist[:limit]


def _filter_sort_paginate(request, products):
    product_filter = ProductFilter(request.GET, queryset=products)
    qs = product_filter.qs.distinct()
    sort = request.GET.get("sirala", "yeni")
    order_field = SORT_OPTIONS.get(sort, SORT_OPTIONS["yeni"])[0]
    qs = qs.order_by(order_field, "-id")
    paginator = Paginator(qs, PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("sayfa"))
    return product_filter, page_obj, sort


def _render_listing(request, page_obj, product_filter, sort, **extra):
    context = {
        "filter": product_filter,
        "page_obj": page_obj,
        "products": page_obj.object_list,
        "sort": sort,
        "sort_options": SORT_OPTIONS,
        "total_count": page_obj.paginator.count,
        "all_sizes": Size.objects.all(),
        "all_colors": Color.objects.all(),
        "selected_sizes": request.GET.getlist("beden"),
        "selected_colors": request.GET.getlist("renk"),
        "price_min": request.GET.get("min_fiyat", ""),
        "price_max": request.GET.get("max_fiyat", ""),
        **extra,
    }
    template = "catalog/_product_grid.html" if request.htmx else "catalog/product_list.html"
    return render(request, template, context)


def product_list(request):
    product_filter, page_obj, sort = _filter_sort_paginate(request, _base_qs())
    return _render_listing(
        request, page_obj, product_filter, sort,
        heading="Tüm Ürünler", current_category=None,
    )


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug, is_active=True)
    descendant_ids = [category.id] + list(
        category.children.values_list("id", flat=True)
    )
    products = _base_qs().filter(category_id__in=descendant_ids)
    product_filter, page_obj, sort = _filter_sort_paginate(request, products)
    return _render_listing(
        request, page_obj, product_filter, sort,
        heading=category.name, current_category=category,
    )


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category").prefetch_related(
            "images", "attributes", "variants__size"
        ),
        slug=slug,
        is_active=True,
    )
    variants = sort_variants_by_size(
        v for v in product.variants.all() if v.is_active
    )
    related = _related_products(product, limit=4)
    context = {
        "product": product,
        "images": list(product.images.all()),
        "attributes": list(product.attributes.all()),
        "variants": variants,
        # Bedensiz Ürün = tek varyant (bedeni yok ya da "Standart"): beden bölümü yok.
        "has_sizes": len(variants) > 1,
        "sold_out": not any(v.in_stock for v in variants),
        "related_products": related,
    }
    return render(request, "catalog/product_detail.html", context)


def search(request):
    query = (request.GET.get("q") or "").strip()
    products = _base_qs()
    if query:
        products = products.filter(
            Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
        )
    else:
        products = products.none()
    product_filter, page_obj, sort = _filter_sort_paginate(request, products)
    return _render_listing(
        request, page_obj, product_filter, sort,
        heading=f'"{query}" için sonuçlar' if query else "Arama",
        query=query, current_category=None, is_search=True,
    )


def favorites(request):
    # Members: DB is the source of truth → render the grid server-side.
    # Guests: keep the localStorage-driven client fetch (favorites_list).
    if request.user.is_authenticated:
        products = list(
            _base_qs()
            .filter(favorited_by__user=request.user)
            .order_by("-favorited_by__created_at")
        )
        return render(
            request,
            "catalog/favorites.html",
            {"server_rendered": True, "products": products},
        )
    return render(request, "catalog/favorites.html", {"server_rendered": False})


def favorites_list(request):
    """Return product cards for the given localStorage favourite ids (HTMX/fetch)."""
    raw_ids = [i for i in request.GET.get("ids", "").split(",") if i.isdigit()]
    ids = [int(i) for i in raw_ids][:100]
    products = list(_base_qs().filter(id__in=ids))
    order = {pid: n for n, pid in enumerate(ids)}
    products.sort(key=lambda p: order.get(p.id, 10**9))
    return render(request, "catalog/_favorites_grid.html", {"products": products})


@require_POST
@login_required
def favorite_toggle(request):
    """Toggle a member's favourite for a product. Returns the new state + count."""
    product_id = request.POST.get("product_id")
    if not (product_id and str(product_id).isdigit()):
        return JsonResponse({"error": "invalid product_id"}, status=400)
    if not Product.objects.filter(id=product_id).exists():
        return JsonResponse({"error": "product not found"}, status=400)

    fav = Favorite.objects.filter(user=request.user, product_id=product_id).first()
    if fav:
        fav.delete()
        favorited = False
    else:
        Favorite.objects.create(user=request.user, product_id=product_id)
        favorited = True
    count = request.user.favorites.count()
    return JsonResponse({"favorited": favorited, "count": count})


@require_POST
@login_required
def favorite_sync(request):
    """One-shot merge of localStorage favourite ids into the account on login.
    Invalid/non-existent ids are silently skipped; conflicts are ignored."""
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "invalid json"}, status=400)

    raw_ids = payload.get("ids", [])
    ids = {int(i) for i in raw_ids if str(i).isdigit()}
    valid_ids = Product.objects.filter(id__in=ids).values_list("id", flat=True)
    Favorite.objects.bulk_create(
        [Favorite(user=request.user, product_id=pid) for pid in valid_ids],
        ignore_conflicts=True,
    )
    return JsonResponse({"count": request.user.favorites.count()})
