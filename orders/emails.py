import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def send_order_confirmation_email(order):
    subject = f"Abruzzo · Siparişiniz alındı ({order.order_number})"
    body = render_to_string(
        "orders/order_confirmation_email.txt",
        {"order": order, "bank_info": settings.BANK_TRANSFER_INFO},
    )
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [order.email])
    except Exception:
        logger.exception(
            "Sipariş onay e-postası gönderilemedi: %s", order.order_number
        )
