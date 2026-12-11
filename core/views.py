from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from catalog.models import Category, Product

from .models import ContactMessage, Subscriber


def home(request):
    featured = list(
        Product.objects.filter(is_active=True, is_featured=True)
        .prefetch_related("images", "variants")[:8]
    )
    newest = (
        Product.objects.filter(is_active=True)
        .prefetch_related("images", "variants")
        .order_by("-created_at")[:8]
    )
    top_categories = Category.objects.filter(is_active=True, parent__isnull=True)[:6]
    categories = []
    for category in top_categories:
        # parent categories (Üst/Alt Giyim) hold no direct products — pull the
        # cover from the category itself plus its sub-categories
        family_ids = [category.id] + list(category.children.values_list("id", flat=True))
        sample = (
            Product.objects.filter(is_active=True, category_id__in=family_ids)
            .annotate(n_images=Count("images"))
            .filter(n_images__gt=0)
            .prefetch_related("images")
            .order_by("-n_images")
            .first()
        )
        categories.append(
            {"category": category, "cover": sample.primary_image if sample else None}
        )
    hero_image = next((p.primary_image for p in featured if p.primary_image), None)
    return render(
        request,
        "core/home.html",
        {
            "featured_products": featured,
            "newest_products": newest,
            "categories": categories,
            "hero_image": hero_image,
        },
    )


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
