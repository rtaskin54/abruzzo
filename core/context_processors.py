from django.conf import settings

from . import pricing


def shop(request):
    """Shop-wide values shown in the layout (top bar, trust band, footer)."""
    return {
        "free_shipping_threshold": pricing.free_shipping_threshold(),
        "contact_email": settings.CONTACT_EMAIL,
        "contact_phone": settings.CONTACT_PHONE,
    }
