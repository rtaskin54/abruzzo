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

**`DEBUG` defaults to `False`.** Without a `.env`, every `manage.py` command stops with `ImproperlyConfigured` because `SECRET_KEY` is required when `DEBUG=False`. Even with a key, the suite fails under `DEBUG=False` because the SSL redirect turns requests into 301s. Run commands with `DEBUG=True` (in `.env` or inline: `DEBUG=True venv/Scripts/python.exe manage.py test`), as CI does.

- **Run dev server:** `venv/Scripts/python.exe manage.py runserver` (storefront at `/`, admin at `/admin/`)
- **Django unit tests (all):** `venv/Scripts/python.exe manage.py test`
- **Single test module/class/method:** `venv/Scripts/python.exe manage.py test orders.tests.test_services` (or `...test_services.CreateOrderTests.test_decrements_stock`)
- **E2E (Playwright):** `npm test` — one core-flow spec (`tests/core-flow.spec.ts`: home → category → PDP → add to cart → login/register → Havale checkout → confirmation) on `desktop` and `mobile` (Chromium) projects, `workers: 1`. No visual snapshots.
- **CSS (Tailwind v4 CLI):** `npm run css:build` (one-off) or `npm run css:watch` next to `runserver`. Source `static/src/app.css` → output `static/css/app.css`, which is **committed**; rebuild and commit it after any template/class change, or CI's stale-CSS check fails.

### E2E gotchas (hard-won)
- Playwright's `webServer` runs `migrate && seed_if_empty && runserver 127.0.0.1:8001 --noreload` with `DEBUG=True`, `BASIC_AUTH_PASSWORD=''` and its own DB `DATABASE_URL=sqlite:///e2e.sqlite3` (gitignored; delete it for a clean DB). `reuseExistingServer` is true locally. **Kill any stale server on :8001 before running E2E** (`netstat.exe -ano | grep :8001` → `taskkill //PID <pid> //F`), otherwise Playwright reuses an old process running stale code.
- The spec registers a fresh buyer (unique e-mail) and adds an address on each run, so it needs only the seeded catalog. Product images live on R2 and don't load locally; don't assert on them.

## Architecture

**Django apps** (`config/settings.py` `INSTALLED_APPS`, all first-party):
- `catalog` — `Category` (self-parenting tree), `Product`, `ProductVariant`/`Size`/`Color`, `ProductImage`, `ProductAttribute` (spec rows), `Favorite`. Owns PLP, PDP, search, and the Trendyol data pipeline.
- `cart` — session-based `Cart` class (not a model) + HTMX mini-cart.
- `core` — home page, info pages, HTMX newsletter (`Subscriber`) + contact form (`ContactMessage`), robots/sitemap.
- `accounts` — auth, address book, "Hesabım" dashboard.
- `orders` — `Order`/`OrderItem`, checkout, order history.

**URL mounting order matters** (`config/urls.py`): `orders.urls` and `catalog.urls` are *both* mounted at `""`; orders is included **before** catalog, so order routes win. Don't reorder without checking for path collisions.

**Auth — do NOT change the user model.** Uses Django's **default `User`** plus a custom `accounts.backends.EmailBackend` that authenticates with email as the username lookup. **Never introduce a custom `AUTH_USER_MODEL`** — it would force a migration reset that destroys the local 406-product dev DB. Login is email+password; `LOGIN_URL=accounts:login`.

**Cross-cutting context processors** (`catalog.context_processors`): `navigation` builds the header category dropdown and counts *descendant* products so parent categories with no direct products still appear; `user_favorites` injects `user_fav_ids` for members.

**Favorites are dual-mode:** guests use `localStorage` (Alpine `$store.fav`); members use the `Favorite` DB table (server-rendered). On login, `init()` does a one-time merge of localStorage → server (`/favori/sync/`) then clears localStorage. The heart toggle is centralized in `base.html`, so product cards/PDP don't each implement it.

**Orders:** `orders/services.py::create_order_from_cart` is the atomic core — `select_for_update` + `F()` stock decrement, raises `OutOfStockError` to roll back. Membership is required (no guest checkout). Payment is Havale/EFT + Kapıda (COD fee `COD_FEE`); real card (iyzico/PayTR) is deferred.

### Trendyol data pipeline
The Trendyol **listing API is Cloudflare-blocked**, but **detail pages return real HTML to plain `requests`**. So the flow is: one-time browser-console capture of the listing → `abruzzo_products.json` → then management commands (all idempotent, resumable):

```bash
venv/Scripts/python.exe manage.py import_trendyol     # listing → Product + 1 image + price
venv/Scripts/python.exe manage.py enrich_trendyol     # detail pages → full gallery, ProductAttribute table, sizes, auto description
venv/Scripts/python.exe manage.py curate_featured     # pick hero + "Öne Çıkanlar" per category
venv/Scripts/python.exe manage.py group_categories    # nest flat categories under Üst/Alt Giyim parents
```

Parsers live in `catalog/importers/`. See `catalog/importers/data/README.md` for the capture snippet.

### Images / thumbnails (easy-thumbnails) — performance-critical
`THUMBNAIL_ALIASES` defines four sizes: `card` (400×600), `card2x` (800×1200), `detail` (900×1350), `thumb` (120×160). easy-thumbnails generates variants **on first request** (read source → Pillow resize → write to storage). On **remote storage (R2), on-the-fly generation is expensive** and a heavy page (PDP resolves ~40 thumbnails) can blow past gunicorn's worker timeout → 500/502 worker-crash cascade. **Always pre-generate all variants before they're served on remote storage:**

```bash
venv/Scripts/python.exe manage.py warm_thumbnails    # generate/cache all 4 aliases for every ProductImage (idempotent)
```

Locally this fills `media/`; the files are then synced to R2 with rclone. On prod, `warm_thumbnails` (run in the startCommand background) only populates the persistent easy-thumbnails DB cache (no generation, no OOM).

## Deployment (Render free + Postgres + Cloudflare R2)

Declarative `render.yaml` (committed). Config is **env-driven via django-environ** (`.env` locally, `.env.example` documents keys). Key behaviors:
- `STORAGES`: media switches to S3/R2 **only when `AWS_STORAGE_BUCKET_NAME` is set**; static uses WhiteNoise compressed manifest only when `DEBUG=False`. Unsigned public media requires `AWS_S3_CUSTOM_DOMAIN` (the `pub-*.r2.dev` domain) — without it, URLs point at the non-public S3 endpoint and 400.
- Security hardening (SSL redirect, HSTS, secure cookies, proxy SSL header) is **gated on `not DEBUG`**.
- `startCommand` runs `migrate → seed_if_empty → ensure_superuser → (warm_thumbnails &) → gunicorn`. migrate/seed are **not** in `buildCommand` (the build env can't reach the private Postgres host).
- `ensure_superuser` exists because Render free tier has **no shell** — it creates an admin from `DJANGO_SUPERUSER_*` env vars, idempotently.

**SQLite → Postgres gotcha:** `varchar`/`max_length` limits are silently ignored by SQLite but enforced by Postgres. A field that fits locally can reject data on prod (already bit `Product.trendyol_url`, now `max_length=500`). When adding/seeding char fields, mind the real Postgres limit.

## Frontend conventions

Server-rendered templates in `templates/` (base + pages + partials). Tailwind v4 CLI: design tokens live in `@theme` in `static/src/app.css` (cream `bg`, `surface`, `ink`, `accent` #E82267 for accents only). Fonts: Instrument Serif (headings) + Inter (UI) from Google Fonts. HTMX 2 and Alpine 3 are vendored in `static/vendor/` (no CDN scripts). Site-wide Alpine stores (`fav`, `ui`) are in `static/js/app.js`; the favourite heart is the `partials/_fav_heart.html` include, never re-implemented per page.

**Template cache gotcha:** the dev server caches templates even with `DEBUG=True`. After editing an **already-served** template, **restart `runserver`** (and bust the browser with `?v=N`) or you'll see stale markup.

## Planning docs

`docs/superpowers/` holds specs and implementation plans (`specs/`, `plans/`) for each phase — read the relevant plan before extending a feature it covers.
