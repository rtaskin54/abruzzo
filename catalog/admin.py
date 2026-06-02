from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Category,
    Color,
    Favorite,
    Product,
    ProductAttribute,
    ProductImage,
    ProductVariant,
    Size,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("image", "preview", "color", "alt", "order")
    readonly_fields = ("preview",)
    autocomplete_fields = ("color",)

    @admin.display(description="Önizleme")
    def preview(self, obj):
        if obj.pk and obj.image:
            return format_html(
                '<img src="{}" style="height:70px;border-radius:4px;" />', obj.image.url
            )
        return "—"


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1
    fields = ("size", "color", "barcode", "price", "stock", "is_active")
    autocomplete_fields = ("size", "color")


class ProductAttributeInline(admin.TabularInline):
    model = ProductAttribute
    extra = 1
    fields = ("name", "value", "order")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "order", "is_active")
    list_editable = ("order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Color)
class ColorAdmin(admin.ModelAdmin):
    list_display = ("name", "hex")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Size)
class SizeAdmin(admin.ModelAdmin):
    list_display = ("name", "order")
    list_editable = ("order",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "base_price",
        "is_active",
        "is_featured",
        "is_new",
        "stock_total",
        "created_at",
    )
    list_filter = ("is_active", "is_featured", "is_new", "category")
    list_editable = ("is_active", "is_featured", "is_new")
    search_fields = ("title", "description", "trendyol_id", "variants__barcode")
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("category",)
    inlines = [ProductImageInline, ProductVariantInline, ProductAttributeInline]
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("title", "slug", "category", "description")}),
        ("Fiyat & durum", {"fields": ("base_price", "is_active", "is_featured", "is_new", "order")}),
        ("Ürün bilgisi", {"fields": ("material", "care_info")}),
        ("Trendyol", {"fields": ("trendyol_id", "trendyol_url"), "classes": ("collapse",)}),
        ("Tarihler", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    @admin.display(description="Stok")
    def stock_total(self, obj):
        return sum(v.stock for v in obj.variants.all())


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("product", "size", "color", "barcode", "effective_price", "stock", "is_active")
    list_filter = ("is_active", "size", "color")
    search_fields = ("product__title", "barcode")
    autocomplete_fields = ("product", "size", "color")


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__email", "user__username", "product__title")
    autocomplete_fields = ("user", "product")
    date_hierarchy = "created_at"
