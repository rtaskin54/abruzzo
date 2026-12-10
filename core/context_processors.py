from django.conf import settings


def shop(request):
    """Shop-wide values shown in the layout (top bar, trust band, footer)."""
    return {
        "free_shipping_threshold": settings.FREE_SHIPPING_THRESHOLD,
        "contact_email": settings.CONTACT_EMAIL,
        "contact_phone": settings.CONTACT_PHONE,
    }
