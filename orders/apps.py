from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"
    verbose_name = "Siparişler"

    def ready(self):
        from cart.signals import before_pricing

        before_pricing.connect(
            _release_before_pricing, dispatch_uid="orders.release_abandoned_card_orders")


def _release_before_pricing(sender, **kwargs):
    """Sepet hesaplanmadan önce yarım kalan kart ödemelerinin stoğu serbest kalsın: yoksa
    o stok yetmiyor sayılır. Bayat sipariş yoksa tek sorgu."""
    from .services import release_abandoned_card_orders

    release_abandoned_card_orders()
