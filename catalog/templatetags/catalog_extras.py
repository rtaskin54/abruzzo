from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def tl(value):
    """Format a number as Turkish Lira: 1299.9 -> '1.299,90 ₺'."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return value
    # 1,299.90  ->  1.299,90  (swap separators)
    formatted = f"{amount:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{formatted} ₺"


@register.filter
def discount_pct(original, current):
    """Whole-number discount percentage between two prices, or '' if none."""
    try:
        original, current = Decimal(str(original)), Decimal(str(current))
        if original > current > 0:
            return int(round((original - current) / original * 100))
    except (InvalidOperation, TypeError, ValueError, ZeroDivisionError):
        pass
    return ""
