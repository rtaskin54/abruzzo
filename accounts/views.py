from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import AddressForm, RegistrationForm
from .models import Address


def _safe_next(request):
    """``next`` from POST or the query string, only if it stays on this site."""
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return None


def register(request):
    next_url = _safe_next(request)
    if request.user.is_authenticated:
        return redirect(next_url or "accounts:dashboard")
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect(next_url or "accounts:dashboard")
    else:
        form = RegistrationForm()
    return render(request, "accounts/register.html", {"form": form, "next": next_url})


@login_required
def dashboard(request):
    """Hesabım: son 3 sipariş ve varsayılan adres (yalnızca kullanıcının kendi kayıtları)."""
    recent_orders = request.user.orders.prefetch_related("items")[:3]
    default_address = request.user.addresses.first()  # ordering: -is_default
    return render(request, "accounts/dashboard.html", {
        "recent_orders": recent_orders,
        "default_address": default_address,
    })


@login_required
def address_list(request):
    addresses = request.user.addresses.all()
    return render(request, "accounts/address_list.html", {"addresses": addresses})


@login_required
def address_create(request):
    next_url = _safe_next(request)
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, "Adres eklendi.")
            return redirect(next_url or "accounts:address_list")
    else:
        form = AddressForm()
    return render(request, "accounts/address_form.html",
                  {"form": form, "title": "Yeni Adres", "next": next_url})


@login_required
def address_edit(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == "POST":
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, "Adres güncellendi.")
            return redirect("accounts:address_list")
    else:
        form = AddressForm(instance=address)
    return render(request, "accounts/address_form.html",
                  {"form": form, "title": "Adresi Düzenle", "next": None})


@login_required
@require_POST
def address_delete(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.delete()
    messages.success(request, "Adres silindi.")
    return redirect("accounts:address_list")
