from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from catalog.models import Product

from .models import ContactMessage, Subscriber


# "Yeni" şeridi: en son eklenen aktif Ürün'ler. created_at değerlerinin hepsi
# aynı gün olduğundan sıra -id ile yapılır (spec #27).
HOME_NEW_COUNT = 24


def home(request):
    new_products = (
        Product.objects.filter(is_active=True)
        .prefetch_related("images")
        .order_by("-id")[:HOME_NEW_COUNT]
    )
    return render(request, "core/home.html", {"new_products": new_products})


def about(request):
    return render(request, "core/about.html")


def contact(request):
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        email = (request.POST.get("email") or "").strip()
        message = (request.POST.get("message") or "").strip()
        errors = {}
        if not name:
            errors["name"] = "Lütfen adınızı girin."
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = "Geçerli bir e-posta adresi girin."
        if not message:
            errors["message"] = "Lütfen mesajınızı yazın."
        if errors:
            return render(
                request,
                "core/_contact_form.html",
                {"errors": errors, "name": name, "email": email, "message": message},
            )
        ContactMessage.objects.create(name=name, email=email, message=message)
        return render(request, "core/_contact_form.html", {"sent": True})
    return render(request, "core/contact.html")


@require_POST
def newsletter(request):
    email = (request.POST.get("email") or "").strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        return render(
            request,
            "core/_newsletter.html",
            {"error": "Geçerli bir e-posta adresi girin."},
        )
    Subscriber.objects.get_or_create(email=email)
    return render(request, "core/_newsletter.html", {"subscribed": True})


def returns(request):
    return render(request, "core/returns.html")


def shipping(request):
    return render(request, "core/shipping.html", {"cod_fee": settings.COD_FEE})


def faq(request):
    return render(request, "core/faq.html")


def robots(request):
    # Demo is private: block every crawler from everything. Served without a
    # template and exempt from Basic Auth so bots can read it.
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")
