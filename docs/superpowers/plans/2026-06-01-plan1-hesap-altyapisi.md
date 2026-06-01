# Plan 1 · Hesap Altyapısı (accounts) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ABRUZZO'ya e-posta + şifre ile çalışan üyelik altyapısı eklemek: kayıt (otomatik giriş), giriş/çıkış, şifre sıfırlama & değiştirme, "Hesabım" paneli ve header entegrasyonu.

**Architecture:** Yeni `accounts` Django app'i. Django'nun **varsayılan `User` modeli** korunur; girişte e-posta kullanmak için özel bir `EmailBackend` eklenir ve kayıtta `username = email` set edilir (mevcut yerel DB sıfırlanmaz). Giriş/çıkış/şifre işlemleri Django'nun yerleşik auth CBV'leriyle, kayıt ve panel özel FBV'lerle yapılır. Şablonlar mevcut `base.html`/tasarım sistemini takip eder.

**Tech Stack:** Django 5.1, django-environ (settings), mevcut Tailwind tabanlı şablonlar, Playwright (E2E), Django `TestCase` (unit).

**Spec:** `docs/superpowers/specs/2026-06-01-uyelik-checkout-design.md` (Bölüm 2 mimari, Bölüm 5 URL, Bölüm 6 ayarlar, Bölüm 8 test). Bu plan o spec'in **sadece üyelik/auth kısmını** kapsar; adres defteri + checkout Plan 2'de, favori senkronu Plan 3'te.

---

## Dosya yapısı

**Oluşturulacak:**
- `accounts/__init__.py`, `accounts/apps.py`, `accounts/admin.py`, `accounts/migrations/__init__.py` (`startapp` üretir)
- `accounts/backends.py` — `EmailBackend` (e-posta ile authenticate)
- `accounts/forms.py` — `RegistrationForm`, `EmailAuthenticationForm`
- `accounts/views.py` — `register`, `dashboard` (FBV)
- `accounts/urls.py` — `app_name="accounts"`, tüm hesap URL'leri
- `accounts/tests/__init__.py`
- `accounts/tests/test_auth.py` — backend, kayıt, giriş, çıkış
- `accounts/tests/test_password.py` — şifre sıfırlama & değiştirme
- `accounts/tests/test_dashboard.py` — panel + header
- `templates/accounts/register.html`, `login.html`, `dashboard.html`
- `templates/accounts/password_reset.html`, `password_reset_done.html`, `password_reset_confirm.html`, `password_reset_complete.html`, `password_reset_email.html`
- `templates/accounts/password_change.html`, `password_change_done.html`
- `tests/accounts.spec.ts` — Playwright E2E

**Değiştirilecek:**
- `config/settings.py` — `INSTALLED_APPS`, auth & e-posta ayarları
- `config/urls.py` — `path("hesap/", include("accounts.urls"))`
- `templates/base.html` — header (masaüstü actions + mobil menü) giriş/hesap durumu
- `.env.example` — e-posta SMTP değişkenleri (yorumlu)

---

## Task 1: `accounts` app'ini oluştur ve ayarları bağla

**Files:**
- Create: `accounts/` (startapp çıktısı), `accounts/backends.py`
- Modify: `config/settings.py`, `config/urls.py`, `.env.example`

- [ ] **Step 1: App'i oluştur**

Run: `python manage.py startapp accounts`
Expected: `accounts/` dizini oluşur (apps.py, models.py, views.py, migrations/ vb.).

- [ ] **Step 2: E-posta auth backend'ini yaz**

Create `accounts/backends.py`:

```python
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailBackend(ModelBackend):
    """Authenticate by e-mail (case-insensitive) instead of username.

    Django's LoginView/`authenticate` pass the form's value as ``username``;
    we look the user up by their unique e-mail. Registration stores
    ``username = email`` so the default User model needs no migration.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        email = kwargs.get("email") or username
        if not email or password is None:
            return None
        try:
            user = UserModel.objects.get(email__iexact=email)
        except UserModel.DoesNotExist:
            UserModel().set_password(password)  # equalise timing
            return None
        except UserModel.MultipleObjectsReturned:
            user = UserModel.objects.filter(email__iexact=email).order_by("id").first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
```

- [ ] **Step 3: Settings'i güncelle**

In `config/settings.py`, add `"accounts",` to the `# local` block of `INSTALLED_APPS` (after `"core",`):

```python
    # local
    "catalog",
    "cart",
    "core",
    "accounts",
```

Then add a new section after `AUTH_PASSWORD_VALIDATORS` (before `# --- Localization`):

```python
# --- Authentication ---
AUTHENTICATION_BACKENDS = [
    "accounts.backends.EmailBackend",
    "django.contrib.auth.backends.ModelBackend",
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# --- Email ---
if DEBUG:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST", default="")
    EMAIL_PORT = env.int("EMAIL_PORT", default=587)
    EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
    EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Abruzzo <noreply@abruzzo.local>")
```

- [ ] **Step 4: URL'leri bağla (stub + include)**

First create a minimal `accounts/urls.py` stub so the include resolves (Task 2 bunu tam haliyle değiştirir):

```python
from django.urls import path

app_name = "accounts"

urlpatterns = []
```

Then in `config/urls.py`, add to `urlpatterns` after the `cart` include (`include` zaten import'lu):

```python
    path("hesap/", include("accounts.urls")),
```

- [ ] **Step 5: `.env.example`'a e-posta değişkenlerini ekle**

Append to `.env.example`:

```bash

# Optional: SMTP e-mail (only used when DEBUG=False; dev uses console backend)
# EMAIL_HOST=smtp.example.com
# EMAIL_PORT=587
# EMAIL_HOST_USER=
# EMAIL_HOST_PASSWORD=
# EMAIL_USE_TLS=True
# DEFAULT_FROM_EMAIL=Abruzzo <noreply@abruzzo.com>
```

- [ ] **Step 6: Sistem kontrolü**

Run: `python manage.py check`
Expected: `System check identified no issues (0 silenced).` (Stub `accounts/urls.py` sayesinde include çözülür.)

- [ ] **Step 7: Commit**

```bash
git add accounts config/settings.py config/urls.py .env.example
git commit -m "feat(accounts): scaffold app, email auth backend, settings wiring"
```

---

## Task 2: Giriş/çıkış URL iskeleti + e-posta giriş formu

**Files:**
- Create: `accounts/forms.py`, `accounts/urls.py`, `accounts/tests/__init__.py`, `accounts/tests/test_auth.py`
- Delete: `accounts/tests.py` (startapp'in ürettiği boş dosya — tests/ paketiyle çakışır)

- [ ] **Step 1: Backend için failing test yaz**

Delete the empty `accounts/tests.py`, then create `accounts/tests/__init__.py` (empty) and `accounts/tests/test_auth.py`:

```python
from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = "Str0ngPass!23"


class EmailBackendTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )

    def test_authenticate_by_email(self):
        self.assertEqual(authenticate(username="a@b.com", password=PW), self.user)

    def test_authenticate_email_case_insensitive(self):
        self.assertEqual(authenticate(username="A@B.COM", password=PW), self.user)

    def test_wrong_password_returns_none(self):
        self.assertIsNone(authenticate(username="a@b.com", password="nope"))

    def test_unknown_email_returns_none(self):
        self.assertIsNone(authenticate(username="x@y.com", password=PW))
```

- [ ] **Step 2: Testi çalıştır, başarısız olduğunu gör**

Run: `python manage.py test accounts.tests.test_auth.EmailBackendTests -v2`
Expected: FAIL/ERROR — `accounts.urls`/form henüz yok ya da backend devrede değilse auth None döner.

- [ ] **Step 3: Giriş formunu yaz**

Create `accounts/forms.py`:

```python
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


class EmailAuthenticationForm(AuthenticationForm):
    """Login form whose 'username' field is an e-mail address."""

    username = forms.EmailField(
        label="E-posta",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )


class RegistrationForm(forms.Form):
    first_name = forms.CharField(label="Ad", max_length=150)
    last_name = forms.CharField(label="Soyad", max_length=150)
    email = forms.EmailField(label="E-posta")
    password1 = forms.CharField(label="Şifre", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Şifre (tekrar)", widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Bu e-posta ile zaten bir hesap var.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Şifreler eşleşmiyor.")
        if p1:
            try:
                validate_password(p1)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self):
        data = self.cleaned_data
        return User.objects.create_user(
            username=data["email"],
            email=data["email"],
            password=data["password1"],
            first_name=data["first_name"],
            last_name=data["last_name"],
        )
```

- [ ] **Step 4: URL'leri yaz**

Replace the stub `accounts/urls.py` (from Task 1) with the full version:

```python
from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import EmailAuthenticationForm

app_name = "accounts"

urlpatterns = [
    path("kayit/", views.register, name="register"),
    path(
        "giris/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=EmailAuthenticationForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("cikis/", auth_views.LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    # --- şifre sıfırlama (genel) ---
    path(
        "sifre-sifirla/",
        auth_views.PasswordResetView.as_view(
            template_name="accounts/password_reset.html",
            email_template_name="accounts/password_reset_email.html",
            success_url=reverse_lazy("accounts:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "sifre-sifirla/gonderildi/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="accounts/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "sifre-sifirla/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/password_reset_confirm.html",
            success_url=reverse_lazy("accounts:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "sifre-sifirla/tamam/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="accounts/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    # --- şifre değiştirme (giriş yapılmış) ---
    path(
        "sifre-degistir/",
        auth_views.PasswordChangeView.as_view(
            template_name="accounts/password_change.html",
            success_url=reverse_lazy("accounts:password_change_done"),
        ),
        name="password_change",
    ),
    path(
        "sifre-degistir/tamam/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="accounts/password_change_done.html"
        ),
        name="password_change_done",
    ),
]
```

- [ ] **Step 5: View'ların geçici iskeletini yaz**

Replace `accounts/views.py` with (tam hali Task 3'te genişler):

```python
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import RegistrationForm


def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("accounts:dashboard")
    else:
        form = RegistrationForm()
    return render(request, "accounts/register.html", {"form": form})


@login_required
def dashboard(request):
    return render(request, "accounts/dashboard.html")
```

- [ ] **Step 6: Backend testini tekrar çalıştır**

Run: `python manage.py test accounts.tests.test_auth.EmailBackendTests -v2`
Expected: PASS (4 test) — backend e-posta ile doğruluyor.

- [ ] **Step 7: Commit**

```bash
git add accounts
git commit -m "feat(accounts): email login form, url map, view skeleton"
```

---

## Task 3: Kayıt akışı (form + şablon, otomatik giriş)

**Files:**
- Create: `templates/accounts/register.html`
- Test: `accounts/tests/test_auth.py` (RegistrationTests eklenir)

- [ ] **Step 1: Failing test yaz**

Append to `accounts/tests/test_auth.py`:

```python
class RegistrationTests(TestCase):
    def _post(self, **over):
        data = {
            "first_name": "Ada",
            "last_name": "Lovelace",
            "email": "ada@example.com",
            "password1": PW,
            "password2": PW,
        }
        data.update(over)
        return self.client.post(reverse("accounts:register"), data)

    def test_get_renders_form(self):
        resp = self.client.get(reverse("accounts:register"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "E-posta")

    def test_valid_registration_creates_user_and_logs_in(self):
        resp = self._post()
        self.assertRedirects(resp, reverse("accounts:dashboard"))
        user = User.objects.get(email="ada@example.com")
        self.assertEqual(user.username, "ada@example.com")
        self.assertEqual(user.first_name, "Ada")
        self.assertIn("_auth_user_id", self.client.session)

    def test_password_mismatch_rejected(self):
        resp = self._post(password2="Different!99")
        self.assertContains(resp, "eşleşmiyor")
        self.assertFalse(User.objects.filter(email="ada@example.com").exists())

    def test_duplicate_email_rejected(self):
        User.objects.create_user(username="ada@example.com", email="ada@example.com", password=PW)
        resp = self._post()
        self.assertContains(resp, "zaten")
        self.assertEqual(User.objects.filter(email="ada@example.com").count(), 1)

    def test_weak_password_rejected(self):
        resp = self._post(password1="12345", password2="12345")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(email="ada@example.com").exists())
```

- [ ] **Step 2: Testi çalıştır, başarısız olduğunu gör**

Run: `python manage.py test accounts.tests.test_auth.RegistrationTests -v2`
Expected: FAIL — `accounts/register.html` şablonu yok (`TemplateDoesNotExist`).

- [ ] **Step 3: Şablonu yaz**

Create `templates/accounts/register.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12">
  <h1 class="text-3xl font-display mb-2">Hesap Oluştur</h1>
  <p class="text-ink-soft mb-8">Zaten üye misin?
    <a href="{% url 'accounts:login' %}" class="text-clay link-underline">Giriş yap</a>.
  </p>
  <form method="post" class="flex flex-col gap-5">
    {% csrf_token %}
    {% if form.non_field_errors %}
      <div class="text-clay text-sm">{{ form.non_field_errors }}</div>
    {% endif %}
    {% for field in form %}
      <label class="flex flex-col gap-1.5">
        <span class="label">{{ field.label }}</span>
        {{ field }}
        {% if field.errors %}<span class="text-clay text-sm">{{ field.errors|striptags }}</span>{% endif %}
      </label>
    {% endfor %}
    <button type="submit" class="btn btn-primary mt-2">Kayıt Ol</button>
  </form>
</section>
{% endblock %}
```

> Not: Form alanları çıplak Django widget'larıdır. Mevcut `static/css/app.css`'te `input`/`select` için temel stil yoksa, bu task'ta `app.css`'e form input'ları için sade bir kural eklemek serbesttir (kapsam: `section form input, section form select`); pixel-perfect stil Plan 2/3'te checkout/adres formlarıyla birlikte ele alınır.

- [ ] **Step 4: Testi çalıştır, geçtiğini gör**

Run: `python manage.py test accounts.tests.test_auth.RegistrationTests -v2`
Expected: PASS (5 test).

- [ ] **Step 5: Commit**

```bash
git add templates/accounts/register.html accounts/tests/test_auth.py static/css/app.css
git commit -m "feat(accounts): registration flow with auto-login"
```

---

## Task 4: Giriş & çıkış şablonları/testleri

**Files:**
- Create: `templates/accounts/login.html`
- Test: `accounts/tests/test_auth.py` (LoginTests, LogoutTests)

- [ ] **Step 1: Failing test yaz**

Append to `accounts/tests/test_auth.py`:

```python
class LoginLogoutTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)

    def test_login_page_renders(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "E-posta")

    def test_login_with_email_redirects_dashboard(self):
        resp = self.client.post(
            reverse("accounts:login"), {"username": "a@b.com", "password": PW}
        )
        self.assertRedirects(resp, reverse("accounts:dashboard"))

    def test_login_honours_next(self):
        resp = self.client.post(
            reverse("accounts:login") + "?next=/sepet/",
            {"username": "a@b.com", "password": PW},
        )
        self.assertRedirects(resp, "/sepet/")

    def test_wrong_password_shows_error(self):
        resp = self.client.post(
            reverse("accounts:login"), {"username": "a@b.com", "password": "nope"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_post_redirects_home_and_clears_session(self):
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(resp, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)
```

- [ ] **Step 2: Testi çalıştır, başarısız olduğunu gör**

Run: `python manage.py test accounts.tests.test_auth.LoginLogoutTests -v2`
Expected: FAIL — `accounts/login.html` yok.

- [ ] **Step 3: Giriş şablonunu yaz**

Create `templates/accounts/login.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12">
  <h1 class="text-3xl font-display mb-2">Giriş Yap</h1>
  <p class="text-ink-soft mb-8">Hesabın yok mu?
    <a href="{% url 'accounts:register' %}" class="text-clay link-underline">Kayıt ol</a>.
  </p>
  <form method="post" class="flex flex-col gap-5">
    {% csrf_token %}
    {% if form.non_field_errors %}
      <div class="text-clay text-sm">{{ form.non_field_errors }}</div>
    {% endif %}
    <label class="flex flex-col gap-1.5">
      <span class="label">E-posta</span>
      {{ form.username }}
    </label>
    <label class="flex flex-col gap-1.5">
      <span class="label">Şifre</span>
      {{ form.password }}
    </label>
    <button type="submit" class="btn btn-primary mt-2">Giriş Yap</button>
    <a href="{% url 'accounts:password_reset' %}" class="text-sm text-ink-soft link-underline">Şifreni mi unuttun?</a>
  </form>
</section>
{% endblock %}
```

- [ ] **Step 4: Testi çalıştır, geçtiğini gör**

Run: `python manage.py test accounts.tests.test_auth.LoginLogoutTests -v2`
Expected: PASS (5 test).

- [ ] **Step 5: Commit**

```bash
git add templates/accounts/login.html accounts/tests/test_auth.py
git commit -m "feat(accounts): login & logout"
```

---

## Task 5: Şifre sıfırlama (4 view + e-posta şablonu)

**Files:**
- Create: `templates/accounts/password_reset.html`, `password_reset_done.html`, `password_reset_confirm.html`, `password_reset_complete.html`, `password_reset_email.html`
- Test: `accounts/tests/test_password.py`

- [ ] **Step 1: Failing test yaz**

Create `accounts/tests/test_password.py`:

```python
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = "Str0ngPass!23"


class PasswordResetTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)

    def test_pages_render(self):
        for name in ("password_reset", "password_reset_done", "password_reset_complete"):
            with self.subTest(page=name):
                self.assertEqual(
                    self.client.get(reverse(f"accounts:{name}")).status_code, 200
                )

    def test_request_sends_email(self):
        resp = self.client.post(reverse("accounts:password_reset"), {"email": "a@b.com"})
        self.assertRedirects(resp, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("a@b.com", mail.outbox[0].to)

    def test_unknown_email_no_leak(self):
        # Django still redirects to 'done' (no account-existence leak)
        resp = self.client.post(reverse("accounts:password_reset"), {"email": "no@one.com"})
        self.assertRedirects(resp, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)
```

- [ ] **Step 2: Testi çalıştır, başarısız olduğunu gör**

Run: `python manage.py test accounts.tests.test_password.PasswordResetTests -v2`
Expected: FAIL — `accounts/password_reset.html` yok.

- [ ] **Step 3: Şablonları yaz**

Create `templates/accounts/password_reset.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12">
  <h1 class="text-3xl font-display mb-2">Şifre Sıfırla</h1>
  <p class="text-ink-soft mb-8">E-posta adresini gir, sana sıfırlama bağlantısı gönderelim.</p>
  <form method="post" class="flex flex-col gap-5">
    {% csrf_token %}
    <label class="flex flex-col gap-1.5">
      <span class="label">E-posta</span>
      {{ form.email }}
      {% if form.email.errors %}<span class="text-clay text-sm">{{ form.email.errors|striptags }}</span>{% endif %}
    </label>
    <button type="submit" class="btn btn-primary mt-2">Bağlantı Gönder</button>
  </form>
</section>
{% endblock %}
```

Create `templates/accounts/password_reset_done.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12 text-center">
  <h1 class="text-3xl font-display mb-3">E-posta Gönderildi</h1>
  <p class="text-ink-soft">Hesabın varsa şifre sıfırlama bağlantısını e-postana gönderdik. Gelen kutunu kontrol et.</p>
  <a href="{% url 'accounts:login' %}" class="btn btn-outline mt-8 inline-block">Girişe Dön</a>
</section>
{% endblock %}
```

Create `templates/accounts/password_reset_confirm.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12">
  {% if validlink %}
    <h1 class="text-3xl font-display mb-6">Yeni Şifre Belirle</h1>
    <form method="post" class="flex flex-col gap-5">
      {% csrf_token %}
      {% if form.non_field_errors %}<div class="text-clay text-sm">{{ form.non_field_errors }}</div>{% endif %}
      <label class="flex flex-col gap-1.5">
        <span class="label">Yeni Şifre</span>
        {{ form.new_password1 }}
        {% if form.new_password1.errors %}<span class="text-clay text-sm">{{ form.new_password1.errors|striptags }}</span>{% endif %}
      </label>
      <label class="flex flex-col gap-1.5">
        <span class="label">Yeni Şifre (tekrar)</span>
        {{ form.new_password2 }}
        {% if form.new_password2.errors %}<span class="text-clay text-sm">{{ form.new_password2.errors|striptags }}</span>{% endif %}
      </label>
      <button type="submit" class="btn btn-primary mt-2">Şifreyi Kaydet</button>
    </form>
  {% else %}
    <h1 class="text-3xl font-display mb-3">Geçersiz Bağlantı</h1>
    <p class="text-ink-soft">Bu sıfırlama bağlantısı geçersiz veya kullanılmış. Lütfen yeniden talep et.</p>
    <a href="{% url 'accounts:password_reset' %}" class="btn btn-outline mt-8 inline-block">Yeniden Dene</a>
  {% endif %}
</section>
{% endblock %}
```

Create `templates/accounts/password_reset_complete.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12 text-center">
  <h1 class="text-3xl font-display mb-3">Şifren Güncellendi</h1>
  <p class="text-ink-soft">Yeni şifrenle giriş yapabilirsin.</p>
  <a href="{% url 'accounts:login' %}" class="btn btn-primary mt-8 inline-block">Giriş Yap</a>
</section>
{% endblock %}
```

Create `templates/accounts/password_reset_email.html` (plain-text body):

```html
Merhaba,

Abruzzo hesabının şifresini sıfırlamak için aşağıdaki bağlantıya tıkla:

{{ protocol }}://{{ domain }}{% url 'accounts:password_reset_confirm' uidb64=uid token=token %}

Bu talebi sen yapmadıysan bu e-postayı yok sayabilirsin.

Abruzzo
```

- [ ] **Step 4: Testi çalıştır, geçtiğini gör**

Run: `python manage.py test accounts.tests.test_password.PasswordResetTests -v2`
Expected: PASS (3 test).

- [ ] **Step 5: Commit**

```bash
git add templates/accounts/password_reset*.html accounts/tests/test_password.py
git commit -m "feat(accounts): password reset flow (Turkish templates)"
```

---

## Task 6: Şifre değiştirme (giriş yapılmış kullanıcı)

**Files:**
- Create: `templates/accounts/password_change.html`, `password_change_done.html`
- Test: `accounts/tests/test_password.py` (PasswordChangeTests)

- [ ] **Step 1: Failing test yaz**

Append to `accounts/tests/test_password.py`:

```python
class PasswordChangeTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)

    def test_requires_login(self):
        resp = self.client.get(reverse("accounts:password_change"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_change_password(self):
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": PW, "new_password1": "NewP@ss!456", "new_password2": "NewP@ss!456"},
        )
        self.assertRedirects(resp, reverse("accounts:password_change_done"))
        self.client.logout()
        self.assertTrue(self.client.login(username="a@b.com", password="NewP@ss!456"))
```

- [ ] **Step 2: Testi çalıştır, başarısız olduğunu gör**

Run: `python manage.py test accounts.tests.test_password.PasswordChangeTests -v2`
Expected: FAIL — `accounts/password_change.html` yok.

- [ ] **Step 3: Şablonları yaz**

Create `templates/accounts/password_change.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12">
  <h1 class="text-3xl font-display mb-6">Şifre Değiştir</h1>
  <form method="post" class="flex flex-col gap-5">
    {% csrf_token %}
    {% if form.non_field_errors %}<div class="text-clay text-sm">{{ form.non_field_errors }}</div>{% endif %}
    {% for field in form %}
      <label class="flex flex-col gap-1.5">
        <span class="label">{{ field.label }}</span>
        {{ field }}
        {% if field.errors %}<span class="text-clay text-sm">{{ field.errors|striptags }}</span>{% endif %}
      </label>
    {% endfor %}
    <button type="submit" class="btn btn-primary mt-2">Kaydet</button>
  </form>
</section>
{% endblock %}
```

Create `templates/accounts/password_change_done.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-md mx-auto px-4 sm:px-6 py-12 text-center">
  <h1 class="text-3xl font-display mb-3">Şifren Değişti</h1>
  <p class="text-ink-soft">Yeni şifren kaydedildi.</p>
  <a href="{% url 'accounts:dashboard' %}" class="btn btn-primary mt-8 inline-block">Hesabıma Dön</a>
</section>
{% endblock %}
```

- [ ] **Step 4: Testi çalıştır, geçtiğini gör**

Run: `python manage.py test accounts.tests.test_password.PasswordChangeTests -v2`
Expected: PASS (2 test).

- [ ] **Step 5: Commit**

```bash
git add templates/accounts/password_change*.html accounts/tests/test_password.py
git commit -m "feat(accounts): logged-in password change"
```

---

## Task 7: "Hesabım" paneli

**Files:**
- Create: `templates/accounts/dashboard.html`
- Test: `accounts/tests/test_dashboard.py`

- [ ] **Step 1: Failing test yaz**

Create `accounts/tests/test_dashboard.py`:

```python
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = "Str0ngPass!23"


class DashboardTests(TestCase):
    def test_requires_login(self):
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_renders_for_logged_in_user(self):
        User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW, first_name="Ada"
        )
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Ada")
        # logout is a POST form, not a bare link
        self.assertContains(resp, reverse("accounts:logout"))
        self.assertContains(resp, reverse("accounts:password_change"))
```

- [ ] **Step 2: Testi çalıştır, başarısız olduğunu gör**

Run: `python manage.py test accounts.tests.test_dashboard.DashboardTests -v2`
Expected: FAIL — `accounts/dashboard.html` yok.

- [ ] **Step 3: Panel şablonunu yaz**

Create `templates/accounts/dashboard.html`:

```html
{% extends "base.html" %}
{% block content %}
<section class="max-w-3xl mx-auto px-4 sm:px-6 py-12">
  <h1 class="text-3xl font-display mb-1">Merhaba, {{ user.first_name|default:user.email }}</h1>
  <p class="text-ink-soft mb-10">Hesap ayarlarını buradan yönetebilirsin.</p>

  <div class="grid sm:grid-cols-2 gap-4">
    {# Siparişlerim ve Adreslerim Plan 2'de aktifleşecek — şimdilik yok #}
    <a href="{% url 'accounts:password_change' %}" class="border border-line rounded-lg p-5 hover:border-clay transition">
      <h2 class="font-display text-lg mb-1">Şifre Değiştir</h2>
      <p class="text-ink-soft text-sm">Hesap şifreni güncelle.</p>
    </a>
    <div class="border border-line rounded-lg p-5">
      <h2 class="font-display text-lg mb-1">Bilgilerim</h2>
      <p class="text-ink-soft text-sm">{{ user.get_full_name }}<br>{{ user.email }}</p>
    </div>
  </div>

  <form method="post" action="{% url 'accounts:logout' %}" class="mt-10">
    {% csrf_token %}
    <button type="submit" class="btn btn-outline">Çıkış Yap</button>
  </form>
</section>
{% endblock %}
```

- [ ] **Step 4: Testi çalıştır, geçtiğini gör**

Run: `python manage.py test accounts.tests.test_dashboard.DashboardTests -v2`
Expected: PASS (2 test).

- [ ] **Step 5: Commit**

```bash
git add templates/accounts/dashboard.html accounts/tests/test_dashboard.py
git commit -m "feat(accounts): Hesabım dashboard"
```

---

## Task 8: Header entegrasyonu (Giriş ↔ Hesabım + çıkış)

**Files:**
- Modify: `templates/base.html` (masaüstü actions ~124-140 arası; mobil menü ~186-192 arası)
- Test: `accounts/tests/test_dashboard.py` (HeaderAuthTests)

- [ ] **Step 1: Failing test yaz**

Append to `accounts/tests/test_dashboard.py`:

```python
class HeaderAuthTests(TestCase):
    def test_anonymous_sees_login_link(self):
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, reverse("accounts:login"))

    def test_authenticated_sees_account_link(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, reverse("accounts:dashboard"))
```

- [ ] **Step 2: Testi çalıştır, başarısız olduğunu gör**

Run: `python manage.py test accounts.tests.test_dashboard.HeaderAuthTests -v2`
Expected: FAIL — anasayfada henüz hesap linki yok.

- [ ] **Step 3: Masaüstü header'a hesap linki ekle**

In `templates/base.html`, inside `{# right: actions #}` (the `<div class="flex items-center justify-end gap-4 sm:gap-5">` block), add this **before** the favorites `<a>` (the one with `aria-label="Favoriler"`):

```html
          {% if user.is_authenticated %}
          <a href="{% url 'accounts:dashboard' %}" aria-label="Hesabım" class="p-1 hidden sm:block">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>
          </a>
          {% else %}
          <a href="{% url 'accounts:login' %}" aria-label="Giriş" class="p-1 hidden sm:block">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>
          </a>
          {% endif %}
```

- [ ] **Step 4: Mobil menüye hesap bağlantıları ekle**

In `templates/base.html`, inside the mobile off-canvas `<nav>`, **after** the "Favorilerim" `<a>` block (the one ending before `<div class="mt-auto pt-6 label">`), add:

```html
      {% if user.is_authenticated %}
      <a href="{% url 'accounts:dashboard' %}" @click="$store.ui.menu=false" class="flex items-center gap-2 py-2 label">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>
        Hesabım
      </a>
      <form method="post" action="{% url 'accounts:logout' %}" class="py-2">
        {% csrf_token %}
        <button type="submit" class="label">Çıkış Yap</button>
      </form>
      {% else %}
      <a href="{% url 'accounts:login' %}" @click="$store.ui.menu=false" class="flex items-center gap-2 py-2 label">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>
        Giriş / Kayıt
      </a>
      {% endif %}
```

- [ ] **Step 5: Testi çalıştır, geçtiğini gör**

Run: `python manage.py test accounts.tests.test_dashboard.HeaderAuthTests -v2`
Expected: PASS (2 test).

- [ ] **Step 6: Tüm accounts unit testlerini çalıştır**

Run: `python manage.py test accounts -v2`
Expected: PASS (tüm test sınıfları yeşil — backend, kayıt, giriş/çıkış, şifre sıfırlama/değiştirme, panel, header).

- [ ] **Step 7: Commit**

```bash
git add templates/base.html accounts/tests/test_dashboard.py
git commit -m "feat(accounts): header login/account state + mobile menu"
```

---

## Task 9: Playwright E2E — kayıt → giriş → panel → çıkış + giriş kapısı

**Files:**
- Create: `tests/accounts.spec.ts`

- [ ] **Step 1: E2E testini yaz**

Create `tests/accounts.spec.ts`:

```ts
import { test, expect } from '@playwright/test';

test.describe('Hesap (kayıt / giriş / kapı)', () => {
  test('kayıt → otomatik giriş → Hesabım → çıkış', async ({ page }) => {
    const email = `e2e_${Date.now()}@example.com`;
    const pw = 'Str0ngPass!23';

    await page.goto('/hesap/kayit/');
    await page.fill('input[name="first_name"]', 'E2E');
    await page.fill('input[name="last_name"]', 'Test');
    await page.fill('input[name="email"]', email);
    await page.fill('input[name="password1"]', pw);
    await page.fill('input[name="password2"]', pw);
    await page.click('button[type="submit"]');

    // auto-login redirects to /hesap/
    await expect(page).toHaveURL(/\/hesap\/$/);
    await expect(page.locator('body')).toContainText('E2E');

    // logout (POST form on dashboard)
    await page.click('form[action="/hesap/cikis/"] button[type="submit"]');
    await expect(page).toHaveURL(/\/$/);
  });

  test('giriş kapısı: korumalı sayfa girişe yönlendirir', async ({ page }) => {
    await page.goto('/hesap/');
    await expect(page).toHaveURL(/\/hesap\/giris\/\?next=/);
  });

  test('giriş yanlış şifrede başarısız', async ({ page }) => {
    await page.goto('/hesap/giris/');
    await page.fill('input[name="username"]', 'yok@example.com');
    await page.fill('input[name="password"]', 'yanlis123');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(/\/hesap\/giris\//);
  });
});
```

- [ ] **Step 2: Tek tarayıcıda çalıştır (yerel)**

Run: `npx playwright test accounts.spec.ts --project=chromium`
Expected: PASS (3 test). Django dev server otomatik başlar (venv).

- [ ] **Step 3: Tüm Django testlerini regresyon için çalıştır**

Run: `python manage.py test -v1`
Expected: PASS — accounts + mevcut catalog/cart/core testleri yeşil.

- [ ] **Step 4: Commit**

```bash
git add tests/accounts.spec.ts
git commit -m "test(accounts): e2e register/login/gate/logout"
```

- [ ] **Step 5: Push & CI doğrulaması**

```bash
git push origin main
```
Then watch CI: `gh run watch $(gh run list --limit 1 --json databaseId -q '.[0].databaseId') --exit-status`
Expected: yeşil (seed_demo verisiyle 26+ fonksiyonel + yeni hesap E2E + a11y; görsel testler CI'da atlanır).

---

## Doğrulama (plan tamamlandığında)

- `python manage.py test accounts` → tüm hesap unit testleri yeşil
- `npx playwright test accounts.spec.ts --project=chromium` → 3 E2E yeşil
- Manuel: `/hesap/kayit/` → kayıt → otomatik `/hesap/` → header'da kişi ikonu → `/hesap/sifre-degistir/` çalışır → çıkış → header'da "Giriş" → `/hesap/sifre-sifirla/` konsola e-posta yazar (DEBUG)
- CI push sonrası yeşil

## Plan 2'ye taşınanlar (bu planda kasıtlı YOK)
- Adres defteri (modeller + CRUD) — Hesabım'a "Adreslerim" kartı Plan 2'de eklenir
- `Order`/`OrderItem`, checkout, sipariş onayı — Hesabım'a "Siparişlerim" kartı Plan 2'de eklenir
- Form input'larının nihai görsel stili (checkout/adres formlarıyla birlikte)
