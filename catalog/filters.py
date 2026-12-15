import django_filters

from .models import Product


class ProductFilter(django_filters.FilterSet):
    """Listing filter: price range only (#22). No size/colour filter in the Demo."""

    min_fiyat = django_filters.NumberFilter(field_name="base_price", lookup_expr="gte")
    max_fiyat = django_filters.NumberFilter(field_name="base_price", lookup_expr="lte")

    class Meta:
        model = Product
        fields = ["min_fiyat", "max_fiyat"]
