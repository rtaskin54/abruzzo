from django import forms
from django.contrib import admin, messages

from .models import Order, OrderItem
from .services import cancel_order


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_title", "size", "color", "unit_price", "quantity", "line_total")
    can_delete = False


class OrderAdminForm(forms.ModelForm):
    """Durum değişikliği stoğu kaydırmasın: iptal yalnızca cancel_order ile (bkz. save_model).

    Yalnızca PENDING sipariş iptal edilebilir (cancel_order'ın kuralı); iptal edilmiş
    sipariş yeniden açılamaz, çünkü iade edilen stok yeniden düşülmez.
    """

    class Meta:
        model = Order
        fields = "__all__"

    def clean_status(self):
        new = self.cleaned_data["status"]
        old = self.instance.status if self.instance.pk else None
        if old is None or new == old:
            return new
        if old == Order.Status.CANCELLED:
            raise forms.ValidationError("İptal edilmiş sipariş yeniden açılamaz.")
        if new == Order.Status.CANCELLED and old != Order.Status.PENDING:
            raise forms.ValidationError(
                "Yalnızca ödeme bekleyen siparişler iptal edilebilir. Onaylanmış siparişin "
                "stoğu otomatik iade edilmez.")
        return new


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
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
    actions = ["cancel_with_stock_return"]

    @admin.action(description="Seçili siparişleri iptal et (stok iade edilir)")
    def cancel_with_stock_return(self, request, queryset):
        cancelled = skipped = 0
        for order in queryset:
            if cancel_order(order):
                cancelled += 1
            else:
                skipped += 1
        if cancelled:
            self.message_user(request, f"{cancelled} sipariş iptal edildi, stokları iade edildi.")
        if skipped:
            self.message_user(
                request,
                f"{skipped} sipariş iptal edilemedi: yalnızca ödeme bekleyen siparişler "
                "iptal edilebilir.",
                messages.WARNING,
            )

    def save_model(self, request, obj, form, change):
        cancelling = (
            change and "status" in form.changed_data and obj.status == Order.Status.CANCELLED
        )
        if not cancelling:
            return super().save_model(request, obj, form, change)
        # Diğer alanlar eski durumla kaydedilir; durumu cancel_order değiştirir ve
        # stoğu (kilit altında, en fazla bir kez) iade eder.
        obj.status = form.initial["status"]
        super().save_model(request, obj, form, change)
        cancel_order(obj)
