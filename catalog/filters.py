import django_filters

from .models import Color, Product, Size


class ProductFilter(django_filters.FilterSet):
    beden = django_filters.ModelMultipleChoiceFilter(
        field_name="variants__size",
        queryset=Size.objects.all(),
        conjoined=False,
    )
    renk = django_filters.ModelMultipleChoiceFilter(
        field_name="variants__color",
        queryset=Color.objects.all(),
        conjoined=False,
    )
    min_fiyat = django_filters.NumberFilter(field_name="base_price", lookup_expr="gte")
    max_fiyat = django_filters.NumberFilter(field_name="base_price", lookup_expr="lte")

    class Meta:
        model = Product
        fields = ["beden", "renk", "min_fiyat", "max_fiyat"]
