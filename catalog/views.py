from django.core.paginator import Paginator
from django.db.models import F, Q
from django.db.models.functions import Abs
from django.shortcuts import get_object_or_404, render

from .filters import ProductFilter
from .models import Category, Color, Product, Size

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
        Product.objects.prefetch_related(
            "images", "variants__size", "variants__color"
        ),
        slug=slug,
        is_active=True,
    )
    variants = list(product.variants.filter(is_active=True))
    related = _related_products(product)
    context = {
        "product": product,
        "variants": variants,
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
    return render(request, "catalog/favorites.html")


def favorites_list(request):
    """Return product cards for the given localStorage favourite ids (HTMX/fetch)."""
    raw_ids = [i for i in request.GET.get("ids", "").split(",") if i.isdigit()]
    ids = [int(i) for i in raw_ids][:100]
    products = list(_base_qs().filter(id__in=ids))
    order = {pid: n for n, pid in enumerate(ids)}
    products.sort(key=lambda p: order.get(p.id, 10**9))
    return render(request, "catalog/_favorites_grid.html", {"products": products})
