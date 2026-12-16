from django.contrib import admin, messages
from django.http import HttpResponseRedirect

from . import status
from .models import CardTransaction, Order, OrderItem
from .refunds import RefundFailed


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_title", "size", "color", "unit_price", "quantity", "line_total")
    can_delete = False


class CardTransactionInline(admin.TabularInline):
    """iyzico kalem kırılımları ve iadeleri: yalnızca görüntülenir."""

    model = CardTransaction
    extra = 0
    fields = readonly_fields = (
        "item_id", "transaction_id", "paid_price", "refunded_at", "refund_reference")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


# Sipariş sayfasındaki geçiş düğmelerinin POST adı: "_status_<eylem adı>".
STATUS_BUTTON_PREFIX = "_status_"


def _perform(modeladmin, request, action, order):
    """Geçişi uygular; True (yapıldı), False (bu durumda yapılamaz) ya da None (iade
    başarısız: neden admin'e hata olarak gösterildi)."""
    try:
        return status.perform(action.name, order)
    except RefundFailed as exc:
        modeladmin.message_user(request, f"{order}: {exc}", messages.ERROR)
        return None


def _bulk_action(action):
    """status.ACTIONS'taki bir geçiş için liste sayfası toplu eylemi."""

    def run(modeladmin, request, queryset):
        outcomes = [_perform(modeladmin, request, action, order) for order in queryset]
        done, skipped, failed = (outcomes.count(True), outcomes.count(False),
                                 outcomes.count(None))
        if done:
            modeladmin.message_user(request, f"{action.label}: {done} sipariş.")
        if skipped:
            modeladmin.message_user(
                request,
                f"{action.label}: {skipped} sipariş atlandı, şu anki durumunda bu işlem "
                "yapılamaz.",
                messages.WARNING,
            )
        if failed:
            modeladmin.message_user(
                request, f"{action.label}: {failed} sipariş yapılamadı, nedeni yukarıda.",
                messages.ERROR)

    run.__name__ = f"status_{action.name}"
    return admin.action(description=f"Seçili siparişler: {action.label}")(run)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Durum yalnızca orders/status.py'nin geçişleriyle değişir: alan salt okunur,
    geçişler toplu eylem ve sipariş sayfasında düğme olarak sunulur."""

    change_form_template = "admin/orders/order/change_form.html"
    list_display = (
        "order_number", "user", "status", "payment_method", "total", "paid_at", "created_at",
    )
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("order_number", "full_name", "email", "phone")
    readonly_fields = (
        "order_number", "status", "subtotal", "shipping_cost", "cod_fee", "total",
        "iyzico_token", "iyzico_payment_id", "paid_at", "refunded_at",
        "iyzico_cancel_reference", "created_at", "updated_at",
    )
    inlines = [OrderItemInline, CardTransactionInline]
    date_hierarchy = "created_at"
    actions = [_bulk_action(action) for action in status.ACTIONS]

    def save_model(self, request, obj, form, change):
        if not change:
            return super().save_model(request, obj, form, change)
        # Yalnızca formda değişen alanlar yazılır: salt okunur durum ve ödeme alanları,
        # sayfa açıkken bir geçiş (ör. iyzico callback'i) onları değiştirdiyse ezilmez.
        if form.changed_data:
            obj.save(update_fields=[*form.changed_data, "updated_at"])

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        context["status_actions"] = status.available_actions(obj) if obj else []
        context["status_button_prefix"] = STATUS_BUTTON_PREFIX
        return super().render_change_form(request, context, add, change, form_url, obj)

    def response_change(self, request, obj):
        name = next(
            (key[len(STATUS_BUTTON_PREFIX):] for key in request.POST
             if key.startswith(STATUS_BUTTON_PREFIX)),
            None,
        )
        action = status.action_named(name) if name else None
        if action is None:
            return super().response_change(request, obj)
        performed = _perform(self, request, action, obj)
        if performed:
            self.message_user(request, f"{obj}: {action.label}.")
        elif performed is False:
            self.message_user(
                request, f"{obj}: şu anki durumunda bu işlem yapılamaz ({action.label}).",
                messages.WARNING)
        return HttpResponseRedirect(request.path)
