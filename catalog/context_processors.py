def user_favorites(request):
    """Configure the central favourite heart (static/js/app.js).

    ``user_fav_ids``: the member's favourite product ids (empty for guests).
    ``fav_config``: what base.html hands to the Alpine ``fav`` store via
    ``json_script``. Guests keep favourites in localStorage; members are seeded
    from the DB and toggle/sync through the server endpoints.
    """
    from django.middleware.csrf import get_token
    from django.urls import reverse

    from .models import Favorite

    auth = request.user.is_authenticated
    ids = (
        list(Favorite.objects.filter(user=request.user).values_list("product_id", flat=True))
        if auth
        else []
    )
    fav_config = {"auth": auth, "ids": ids}
    if auth:
        fav_config.update(
            toggleUrl=reverse("catalog:favorite_toggle"),
            syncUrl=reverse("catalog:favorite_sync"),
            csrf=get_token(request),
        )
    return {"user_fav_ids": ids, "fav_config": fav_config}


def navigation(request):
    """Single-level categories for the header strip (#22), in ``Category.order``.

    Only active categories that directly hold at least one active product are
    listed. The old Üst/Alt Giyim grouping is not shown: parents without direct
    products drop out.
    """
    from django.db.models import Count, Q

    from .models import Category

    nav_categories = list(
        Category.objects.filter(is_active=True)
        .annotate(live_count=Count("products", filter=Q(products__is_active=True)))
        .filter(live_count__gt=0)
        .order_by("order", "name")
    )
    return {"nav_categories": nav_categories}
