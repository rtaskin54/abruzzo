from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from catalog.queries import new_products

from .models import Subscriber


def home(request):
    # "Yeni" şeridi: /yeni/ sayfasıyla aynı küme (son 24 aktif Ürün, -id).
    return render(request, "core/home.html", {"new_products": new_products()})


def about(request):
    return render(request, "core/about.html")


@require_GET
def contact(request):
    # #41: İletişim yalnızca e-posta/telefon; form yok (ContactMessage modeli kodda kalır).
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
