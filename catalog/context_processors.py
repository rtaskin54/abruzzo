def user_favorites(request):
    """Expose the logged-in user's favourite product ids so the Alpine fav store
    can be seeded from the DB (members) instead of localStorage. Empty for guests."""
    if not request.user.is_authenticated:
        return {"user_fav_ids": []}
    from .models import Favorite

    ids = list(
        Favorite.objects.filter(user=request.user).values_list("product_id", flat=True)
    )
    return {"user_fav_ids": ids}


def navigation(request):
    """Top-level categories for the header nav, each with its live sub-categories.

    A top-level category is shown if it has live products itself OR any of its
    sub-categories does. Parent categories (Üst Giyim, Alt Giyim) hold no direct
    products — their products live in the children — so we also count descendants.
    Each returned category carries a ``live_children`` list (active sub-categories
    that have products), which the template uses to decide link vs. dropdown.
    """
    from django.db.models import Count, Prefetch, Q

    from .models import Category

    live = Q(products__is_active=True)
    children_qs = (
        Category.objects.filter(is_active=True)
        .annotate(live_count=Count("products", filter=live, distinct=True))
        .filter(live_count__gt=0)
        .order_by("order", "name")
    )
    parents = (
        Category.objects.filter(is_active=True, parent__isnull=True)
        .annotate(own_count=Count("products", filter=live, distinct=True))
        .prefetch_related(Prefetch("children", queryset=children_qs, to_attr="live_children"))
        .order_by("order", "name")
    )
    nav_categories = [c for c in parents if c.own_count > 0 or c.live_children]
    return {"nav_categories": nav_categories}
