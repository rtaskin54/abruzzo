from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_title", "size", "color", "unit_price", "quantity", "line_total")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number", "user", "status", "payment_method", "total", "paid_at", "created_at",
    )
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("order_number", "full_name", "email", "phone")
    readonly_fields = (
        "order_number", "subtotal", "shipping_cost", "cod_fee", "total",
        "iyzico_token", "iyzico_payment_id", "paid_at", "created_at", "updated_at",
    )
    inlines = [OrderItemInline]
    date_hierarchy = "created_at"
