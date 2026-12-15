"""Shared storefront querysets (#35)."""

from .models import Product

NEW_PRODUCTS_COUNT = 24


def new_products(limit=NEW_PRODUCTS_COUNT):
    """"Yeni": the last `limit` active Ürün by -id (every created_at is the same
    day, so id is the only usable recency signal). Images prefetched for cards.
    Used by the Yeni page; the home page strip shows the same set."""
    return (
        Product.objects.filter(is_active=True)
        .prefetch_related("images")
        .order_by("-id")[:limit]
    )
