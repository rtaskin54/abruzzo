"""Django settings for the Abruzzo e-commerce project.

Configuration is read from a .env file via django-environ. See .env.example.
"""
import sys
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["127.0.0.1", "localhost"]),
)
environ.Env.read_env(BASE_DIR / ".env")

DEBUG = env("DEBUG")
# Prod'da (DEBUG=False) varsayılan anahtar yok: env'de yoksa uygulama başlamaz.
SECRET_KEY = env("SECRET_KEY", default="")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY env değişkeni DEBUG=False iken zorunludur.")
    SECRET_KEY = "dev-insecure-change-me"
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
    # third-party
    "django_htmx",
    "django_filters",
    "easy_thumbnails",
    # local
    "catalog",
    "cart",
    "core",
    "accounts",
    "orders",
]

MIDDLEWARE = [
    "core.middleware.NoindexMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.BasicAuthMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
]

ROOT_URLCONF = "config.urls"

# --- Demo access gate (core.middleware.BasicAuthMiddleware) ---
# Single shared password; any username is accepted. Empty = gate off (local dev).
BASIC_AUTH_PASSWORD = env("BASIC_AUTH_PASSWORD", default="")
# iyzico POSTs the payment result here, so it must bypass the gate (exact
# path match). The callback view (#38) should be routed at this same path.
IYZICO_CALLBACK_PATH = "/odeme/iyzico/callback/"

# --- iyzico Checkout Form (orders.iyzico, #38) ---
IYZICO_API_KEY = env("IYZICO_API_KEY", default="")
IYZICO_SECRET_KEY = env("IYZICO_SECRET_KEY", default="")
# Boş bırakılan env (Render sync: false) da sandbox demektir.
IYZICO_BASE_URL = env("IYZICO_BASE_URL", default="") or "https://sandbox-api.iyzipay.com"
# Yalnız marketplace hesaplarda (ör. herkese açık örnek sandbox anahtarları) gerekir:
# tanımlıysa her sepet kalemine subMerchantKey eklenir.
IYZICO_SUBMERCHANT_KEY = env("IYZICO_SUBMERCHANT_KEY", default="")

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "catalog.context_processors.navigation",
                "catalog.context_processors.user_favorites",
                "cart.context_processors.cart",
                "core.context_processors.shop",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Default to local SQLite; override with DATABASE_URL (e.g. Postgres) in prod.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
if env("DATABASE_URL", default=None):
    DATABASES["default"] = env.db("DATABASE_URL")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Test koşusu: PBKDF2 her kayıt/girişte saniyeler sürüyor (auth testleri 4-8 sn).
if sys.argv[1:2] == ["test"]:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# --- Authentication ---
AUTHENTICATION_BACKENDS = [
    "accounts.backends.EmailBackend",
    "django.contrib.auth.backends.ModelBackend",
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# --- Email ---
# Demo: her ortamda console backend (e-postalar log'a düşer, gerçek e-posta gitmez).
# Canlı: EMAIL_BACKEND env'den smtp'ye çevrilir + SMTP env'leri.
EMAIL_BACKEND = env(
    "EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Abruzzo <noreply@abruzzo.local>")

# --- Logging ---
# Django'nun varsayılanı DEBUG=False iken hataları yalnız ADMINS'e e-postayla yollar
# (ADMINS yok → hiçbir yere). Burada her şey stderr'e gider; Render bunu loglarında
# gösterir. django.request yalnız ERROR: 5xx traceback'leri görünür, Basic Auth'un
# 401'leri ve 404'ler log'u doldurmaz.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "{levelname} {name}: {message}", "style": "{"}},
    "handlers": {"stderr": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["stderr"], "level": "WARNING"},
    "loggers": {"django.request": {"level": "ERROR"}},
}

# --- Orders / shipping ---
SHIPPING_FLAT_FEE = env.float("SHIPPING_FLAT_FEE", default=49.90)
FREE_SHIPPING_THRESHOLD = env.float("FREE_SHIPPING_THRESHOLD", default=750.00)
COD_FEE = env.float("COD_FEE", default=29.90)
# Footer / İletişim sayfası (Demo: form yok, yalnız e-posta + telefon)
CONTACT_EMAIL = env("CONTACT_EMAIL", default="destek@abruzzo.com.tr")
CONTACT_PHONE = env("CONTACT_PHONE", default="0850 000 00 00")
BANK_TRANSFER_INFO = {
    "bank_name": env("BANK_NAME", default="Ziraat Bankası"),
    "account_holder": env("BANK_ACCOUNT_HOLDER", default="Abruzzo Tekstil Ltd. Şti."),
    "iban": env("BANK_IBAN", default="TR00 0000 0000 0000 0000 0000 00"),
}

# --- Localization (Turkish) ---
LANGUAGE_CODE = "tr"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True

# --- Static & media ---
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# --- Storage backends (Django 5 STORAGES) ---
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# Prod statik: WhiteNoise sıkıştırılmış + hash'li manifest (yalnız DEBUG=False).
if not DEBUG:
    STORAGES["staticfiles"]["BACKEND"] = "whitenoise.storage.CompressedManifestStaticFilesStorage"

# Media: S3-uyumlu (Cloudflare R2) — yalnız bucket env'i verildiyse, aksi halde dosya sistemi.
AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME", default="")
if AWS_STORAGE_BUCKET_NAME:
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage"}
    AWS_S3_ENDPOINT_URL = env("AWS_S3_ENDPOINT_URL")
    AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY")
    AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME", default="auto")
    AWS_QUERYSTRING_AUTH = False          # imzasız, public-read media URL'leri
    AWS_S3_FILE_OVERWRITE = False
    _custom_domain = env("AWS_S3_CUSTOM_DOMAIN", default="")
    if _custom_domain:
        AWS_S3_CUSTOM_DOMAIN = _custom_domain
    # easy-thumbnails üretilen thumbnail'ları da default (R2) storage'a yazsın
    THUMBNAIL_DEFAULT_STORAGE_ALIAS = "default"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- easy-thumbnails presets ---
THUMBNAIL_ALIASES = {
    "": {
        "card": {"size": (400, 600), "crop": "smart", "upscale": True},
        "card2x": {"size": (800, 1200), "crop": "smart", "upscale": True},
        "detail": {"size": (900, 1350), "crop": False},
        "thumb": {"size": (120, 160), "crop": "smart", "upscale": True},
    },
}

# --- Trendyol bootstrap ---
TRENDYOL_STORE_ID = env("TRENDYOL_STORE_ID", default="1196260")

# --- Security (yalnız DEBUG=False; Render TLS'i proxy'de sonlandırır) ---
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600)  # demo'da kısa
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # Yalnız başlık direktifi (check --deploy W021). Preload listesine elle
    # başvuru + max-age >= 1 yıl gerekir; Demo'nun kısa max-age'i ile etkisizdir.
    SECURE_HSTS_PRELOAD = True
    CSRF_TRUSTED_ORIGINS = env.list(
        "CSRF_TRUSTED_ORIGINS", default=["https://*.onrender.com"]
    )
