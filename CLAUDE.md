# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Abruzzo is a women's apparel e-commerce site (Turkish UI) for a brand that also sells on Trendyol. Pure Django (server-rendered templates + admin), Tailwind v4 (CLI, compiled CSS committed), HTMX, and Alpine.js — no SPA, no DRF.

## Commands

There is **no activated virtualenv in tool calls** — always invoke Python via the venv interpreter directly (Windows). The `venv/` is gitignored and **not present in a fresh clone or git worktree**; create it first if `venv/Scripts/python.exe` doesn't exist (system Python has no Django):

```bash
python -m venv venv && venv/Scripts/python.exe -m pip install -r requirements.txt   # one-time, per checkout/worktree
venv/Scripts/python.exe manage.py <command>     # runserver, migrate, test, etc.
```

There is also no `db.sqlite3` in a fresh checkout: `migrate` then `seed_if_empty` (loads the catalog fixture) to get a dev DB.

**`DEBUG` defaults to `False`.** Without a `.env`, every `manage.py` command stops with `ImproperlyConfigured` because `SECRET_KEY` is required when `DEBUG=False`. Even with a key, the suite fails under `DEBUG=False` because the SSL redirect turns requests into 301s. Run commands with `DEBUG=True` (in `.env` or inline: `DEBUG=True PYTHONUTF8=1 venv/Scripts/python.exe manage.py test`), as CI does. `PYTHONUTF8=1` keeps Turkish output readable on Windows.

- **Run dev server:** `venv/Scripts/python.exe manage.py runserver` (storefront at `/`, admin at `/admin/`)
- **Django unit tests (all):** `venv/Scripts/python.exe manage.py test` (SQLite locally; CI's `unit.yml` runs it on Postgres with `flake8` and `makemigrations --check`)
- **Single test module/class/method:** `venv/Scripts/python.exe manage.py test orders.tests.test_services` (or `...test_services.CreateOrderTests.test_decrements_stock`)
- **E2E (Playwright):** `npm test` — one core-flow spec (`tests/core-flow.spec.ts`: home → category → PDP → add to cart → login/register → Havale checkout → confirmation) on `desktop` and `mobile` (Chromium) projects, `workers: 1`. No visual snapshots.
- **CSS (Tailwind v4 CLI):** `npm run css:build` (one-off) or `npm run css:watch` next to `runserver`. Source `assets/app.css` → output `static/css/app.css`, which is **committed**; rebuild and commit it after any template/class change, or CI's stale-CSS check fails.

### E2E gotchas (hard-won)
- Playwright's `webServer` runs `migrate && seed_if_empty && runserver 127.0.0.1:8001 --noreload` with `DEBUG=True`, `BASIC_AUTH_PASSWORD=''` and its own DB `DATABASE_URL=sqlite:///e2e.sqlite3` (gitignored; delete it for a clean DB). `reuseExistingServer` is true locally. **Kill any stale server on :8001 before running E2E** (`netstat.exe -ano | grep :8001` → `taskkill //PID <pid> //F`), otherwise Playwright reuses an old process running stale code.
- The spec registers a fresh buyer (unique e-mail) and adds an address on each run, so it needs only the seeded catalog. Product images live on R2 and don't load locally; don't assert on them.

## Architecture

**Django apps** (`config/settings.py` `INSTALLED_APPS`, all first-party):
- `catalog` — `Category` (self-parenting tree), `Product`, `ProductVariant`/`Size`/`Color`, `ProductImage`, `ProductAttribute` (spec rows), `Favorite`. Owns PLP, PDP, search, and the Trendyol data pipeline.
- `cart` — session-based `Cart` class (not a model) and the cart page. Add-to-cart (PDP) is an HTMX POST that returns a toast (`cart/_add_toast.html`) plus an out-of-band header counter (`cart/_cart_count.html`); there is no drawer/mini-cart.
- `core` — home page, info pages (contact is GET-only: e-mail/phone, no form), robots, Demo middleware (`core/middleware.py`), shared fee rules (`core/pricing.py`: shipping, free-shipping threshold, COD fee; read by both `cart` and `orders`, so neither imports the other). The `Subscriber`/`ContactMessage` models and the newsletter view stay in code, but nothing links to them (#41).
- `accounts` — auth, address book, "Hesabım" dashboard.
- `orders` — `Order`/`OrderItem`, checkout (Havale / Kapıda / Kart), result page, order history, iyzico client.

**URL mounting order matters** (`config/urls.py`): `orders.urls` and `catalog.urls` are *both* mounted at `""`; orders is included **before** catalog, so order routes win. Don't reorder without checking for path collisions.

**Auth — do NOT change the user model.** Uses Django's **default `User`** plus a custom `accounts.backends.EmailBackend` that authenticates with email as the username lookup. **Never introduce a custom `AUTH_USER_MODEL`** — it would force a migration reset that destroys the local 406-product dev DB. Login is email+password; `LOGIN_URL=accounts:login`.

**Cross-cutting context processors** (`catalog.context_processors`): `navigation` builds the flat, single-level header category strip (`nav_categories`: active categories that *directly* hold an active product, in `Category.order`); `user_favorites` injects `user_fav_ids` and the `fav_config` JSON for the Alpine `fav` store.

**Favorites are dual-mode:** guests use `localStorage` (Alpine `$store.fav`); members use the `Favorite` DB table (server-rendered). On login, `init()` does a one-time merge of localStorage → server (`/favori/sync/`) then clears localStorage. Only active products can be favourited. The heart is one include (`partials/_fav_heart.html`) driven by the store in `static/js/app.js`; see Frontend conventions.

**Orders:** `orders/services.py::create_order_from_cart` is the atomic core — `select_for_update` + `F()` stock decrement, raises `OutOfStockError` to roll back. Membership is required (no guest checkout). Per-method differences (initial status, Kapıda fee, online payment, note template `orders/_payment_note_<value>.html`) live in one map, `orders/payment_methods.py`: a new method needs a `PaymentMethod` value, a policy there and that template. Templates and views ask the order (`order.awaiting_online_payment`, `order.awaiting_bank_transfer`, `order.payment_policy`), never compare `payment_method` to a value (`orders/tests/test_payment_method_rule.py` fails on it).
- **Status:** Havale and Kart start `PENDING` (stock reserved), Kapıda `CONFIRMED`. There is no separate "awaiting card" status: `PENDING` + `KART` is it (`services.awaiting_card_payment()`).
- **Cancelling:** `cancel_order` cancels only `PENDING` orders and returns stock with `F()`, at most once. In admin, use the "Seçili siparişleri iptal et (stok iade edilir)" action or set the status to İptal (both go through `cancel_order`); the admin form refuses cancelling a non-`PENDING` order and reopening a cancelled one, because neither would move stock.
- **Kart (iyzico Checkout Form, sandbox):** `orders/iyzico.py` is a thin `requests` client (no SDK): `initialize` / `retrieve`, HMAC-SHA256 response signatures. Checkout creates the `PENDING` order, then redirects to iyzico. iyzico's browser POSTs to `iyzico_callback` at `settings.IYZICO_CALLBACK_PATH` (CSRF-exempt, session-less, finds the order by token, always 303 to the result page). `settle_card_payment` / `apply_payment_result` treat the retrieve result as final: paid + fraud 1 → `CONFIRMED`; fraud review or unverifiable → stays `PENDING`; anything else → `cancel_order`.
- **Result page** (`orders:confirmation`) is the only place the cart is cleared: for the order this session just placed, Havale/Kapıda clear unless cancelled; Kart clears only once `CONFIRMED` (a `PENDING` card order keeps the cart, and reopening the page after confirmation clears it).
- **Lazy cleanup (no cron):** `release_abandoned_card_orders` runs at the top of `order_list` and in checkout POST right before `create_order_from_cart`. It settles `PENDING`+`KART` orders older than 35 min (iyzico tokens expire at 30) without a payment id, at most 3 per pass, with a short retrieve timeout, and stops the pass at the first `IyzicoError`: it runs inside a request, under gunicorn's timeout. Order: never-checked first, then least recently checked (`Order.payment_checked_at`, stamped on every attempt), so an order that stays `PENDING` (unverifiable result) or keeps erroring rotates to the back instead of blocking newer ones.

### Demo catalog (fixture flow)
The catalog comes from a committed fixture, not from Trendyol. `catalog/demo/kaynak_katalog.json` is the raw 406-product import (input only; don't edit). `prepare_demo_catalog` (idempotent) turns it into the Demo catalog: hides baby/men/other-brand products and the duplicate Trendyol listings in `catalog/demo/tekrar_eden_urunler.txt` (`is_active=False`), deletes the info-card images listed in `catalog/demo/bilgi_karti_gorselleri.txt`, remaps to the seven flat categories, applies the human-reviewed names in `catalog/demo/ad_temizligi.csv`, and drops blacklisted spec rows. Its output is dumped to `catalog/fixtures/catalog_demo.json`, which `seed_if_empty` loads on an empty DB (locally and in Render's startCommand). To regenerate after editing the CSV, use a throwaway DB:

```bash
export DEBUG=True DATABASE_URL=sqlite:///_demo_build.sqlite3 PYTHONUTF8=1
venv/Scripts/python.exe manage.py migrate -v0
venv/Scripts/python.exe manage.py loaddata catalog/demo/kaynak_katalog.json
venv/Scripts/python.exe manage.py prepare_demo_catalog
venv/Scripts/python.exe manage.py dumpdata catalog --exclude catalog.Favorite --indent 2 -o catalog/fixtures/catalog_demo.json
rm -f _demo_build.sqlite3
```

### Trendyol data pipeline (historical)
How `kaynak_katalog.json` was originally built. The listing API is Cloudflare-blocked and detail pages now return 403, so `import_trendyol` / `enrich_trendyol` no longer run end-to-end; parsers live in `catalog/importers/`. `curate_featured` and `group_categories` predate the Demo: the storefront no longer shows "Öne Çıkanlar" or Üst/Alt Giyim grouping, so their output is cosmetic.

### Images / thumbnails (easy-thumbnails) — performance-critical
`THUMBNAIL_ALIASES` defines four sizes: `card` (400×600), `card2x` (800×1200), `detail` (900×1350), `thumb` (120×160). easy-thumbnails generates variants **on first request** (read source → Pillow resize → write to storage). On **remote storage (R2), on-the-fly generation is expensive** and a heavy page (PDP resolves ~40 thumbnails) can blow past gunicorn's worker timeout → 500/502 worker-crash cascade. **Always pre-generate all variants before they're served on remote storage:**

```bash
venv/Scripts/python.exe manage.py warm_thumbnails    # generate/cache all 4 aliases for every ProductImage (idempotent)
```

Locally this fills `media/`; the files are then synced to R2 with rclone. On prod, `warm_thumbnails` (run in the startCommand background) only populates the persistent easy-thumbnails DB cache (no generation, no OOM).

## Deployment (Render free + Neon Postgres + Cloudflare R2)

Declarative `render.yaml` (committed; service `abruzzo-demo`, `region: frankfurt` to sit next to Neon). Config is **env-driven via django-environ** (`.env` locally, `.env.example` documents keys). Key behaviors:
- **Which Blueprint and branch:** the live Blueprint is linked to `feat/yeni-demo` (Render can't change a Blueprint's branch) and reads `render.yaml` from there; the service deploys `main` via `branch: main`. A `render.yaml` change therefore reaches Render only once `feat/yeni-demo` is fast-forwarded to `main`. The old Blueprint linked to `main` has Auto Sync off.
- **Database is Neon, not Render Postgres** (no `databases:` block). `DATABASE_URL` is `sync: false`, set in the Render dashboard to Neon's **direct (non-pooled)** connection string.
- `healthCheckPath: /robots.txt`, because `/` returns 401 behind the Demo gate. Keep the health check on a gate-exempt path (`core/test_render_blueprint.py` guards this).
- `STORAGES`: media switches to S3/R2 **only when `AWS_STORAGE_BUCKET_NAME` is set**; static uses WhiteNoise compressed manifest only when `DEBUG=False`. Unsigned public media requires `AWS_S3_CUSTOM_DOMAIN` (the `pub-*.r2.dev` domain) — without it, URLs point at the non-public S3 endpoint and 400.
- Security hardening (SSL redirect, HSTS, secure cookies, proxy SSL header) is **gated on `not DEBUG`**.
- `startCommand` runs `migrate → seed_if_empty → ensure_superuser → ensure_demo_shopper → (warm_thumbnails &) → gunicorn`. migrate/seed are **not** in `buildCommand` (they run at start, against the runtime `DATABASE_URL`).
- `ensure_superuser` exists because Render free tier has **no shell** — it creates an admin from `DJANGO_SUPERUSER_*` env vars, idempotently.
- **Demo gate:** `core.middleware.BasicAuthMiddleware` locks the whole site behind one shared password (`BASIC_AUTH_PASSWORD`; empty = off, as locally and in tests). Exempt paths: `/robots.txt` and `IYZICO_CALLBACK_PATH` (iyzico must reach it). `NoindexMiddleware` adds `X-Robots-Tag: noindex` to every response and robots.txt is `Disallow: /`.
- **iyzico env:** `IYZICO_API_KEY`, `IYZICO_SECRET_KEY`, `IYZICO_BASE_URL` (empty → sandbox), and `IYZICO_SUBMERCHANT_KEY`: optional, only for marketplace accounts such as iyzico's public sandbox sample keys, which reject baskets without a `subMerchantKey` (error 5077). When set, every basket item carries it.
- E-mail uses the console backend everywhere (the Demo sends no real mail).

**SQLite → Postgres gotcha:** SQLite ignores `max_length` and `FOR UPDATE`; Postgres enforces both (bit `Product.trendyol_url` and `create_order_from_cart`). Local runs use SQLite, so CI's Postgres job is the real check: read its result before calling DB work done.

## Frontend conventions

Server-rendered templates in `templates/` (base + pages + partials). Tailwind v4 CLI: design tokens live in `@theme` in `assets/app.css` (cream `bg`, `surface`, `ink`, `accent` #E82267 for accents only). Fonts: Instrument Serif (headings) + Inter (UI) from Google Fonts. HTMX 2 and Alpine 3 are vendored in `static/vendor/` (no CDN scripts). Site-wide Alpine stores (`fav`, `ui`) are in `static/js/app.js`; the favourite heart is the `partials/_fav_heart.html` include, never re-implemented per page.

**Template cache gotcha:** the dev server caches templates even with `DEBUG=True`. After editing an **already-served** template, **restart `runserver`** (and bust the browser with `?v=N`) or you'll see stale markup.

## Planning docs

`docs/superpowers/` holds specs and implementation plans (`specs/`, `plans/`) for each phase — read the relevant plan before extending a feature it covers.
