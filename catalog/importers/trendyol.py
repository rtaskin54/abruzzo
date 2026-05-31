"""Parse captured Trendyol seller-store data into normalised product dicts.

The capture file (produced from the seller-store search API via a real browser
session, since Trendyol is behind Cloudflare bot protection) has the shape::

    {
      "total": N, "pages": P,
      "products": [
        {id, name, url, price, originalPrice, images, category,
         brand, stock, isOneSize, variantValue},
        ...
      ]
    }

These functions are pure and unit-tested against a fixture; the management
command ``import_trendyol`` uses them to upsert the catalog.
"""
import json
import re
from decimal import Decimal, InvalidOperation

TRENDYOL_BASE = "https://www.trendyol.com"


def hi_res(url: str, width: int = 1200) -> str:
    """Upgrade a Trendyol CDN image URL to a larger render width.

    e.g. ``/mnresize/400/-/ty.../1_org_zoom.jpg`` -> ``/mnresize/1200/-/ty...``
    """
    if not url:
        return url
    return re.sub(r"/mnresize/\d+/-/", f"/mnresize/{width}/-/", url)


def _decimal(value):
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None


# Ordered keyword -> category map (first match wins; order matters, e.g. "bebek
# tişört" must hit Bebek before Tişört). Used when the source has no category.
_CATEGORY_KEYWORDS = [
    ("Bebek & Çocuk", ("bebek", "çocuk", "0-3 yaş", "0-3 ay")),
    ("Tayt", ("tayt", "capri", "tozluk")),
    ("Sweatshirt", ("sweat", "hoodie", "kapüşonlu")),
    ("Tişört", ("tişört", "t-shirt", "tshirt", "tisort")),
    ("Atlet & Büstiyer", ("atlet", "büstiyer", "bralet", "bustiyer")),
    ("Bluz & Gömlek", ("bluz", "gömlek", "gomlek", "crop", "body")),
    ("Elbise & Tulum", ("elbise", "tulum")),
    ("Kazak & Triko", ("kazak", "triko", "süveter", "hırka", "hirka")),
    ("Etek", ("etek",)),
    ("Şort", ("şort", "sort")),
    ("Pantolon", ("pantolon", "jean", "kot ", "eşofman", "jogger", "esofman")),
    ("Dış Giyim", ("ceket", "mont", "kaban", "trençkot", "yelek", "blazer")),
]


def infer_category(title: str) -> str:
    """Best-effort category from a product title (Trendyol listing has none in DOM)."""
    text = (title or "").lower()
    for name, keywords in _CATEGORY_KEYWORDS:
        if any(k in text for k in keywords):
            return name
    return "Diğer"


def normalize(raw: dict):
    """Map one captured product entry to normalised fields, or None if unusable."""
    tid = raw.get("id")
    title = (raw.get("name") or "").strip()
    title = re.sub(r"^abruzzo\s+", "", title, flags=re.IGNORECASE).strip()
    if not tid or not title:
        return None

    price = _decimal(raw.get("price")) or _decimal(raw.get("originalPrice")) or Decimal("0.00")
    original = _decimal(raw.get("originalPrice"))
    images = [hi_res(u) for u in (raw.get("images") or []) if u]

    url = raw.get("url") or ""
    if url.startswith("/"):
        url = TRENDYOL_BASE + url

    try:
        stock = int(raw.get("stock"))
    except (TypeError, ValueError):
        stock = 10

    return {
        "trendyol_id": str(tid),
        "title": title,
        "base_price": price,
        "original_price": original,
        "category": (raw.get("category") or "").strip() or infer_category(title),
        "images": images,
        "trendyol_url": url,
        "stock": max(stock, 0),
        "variant_value": (raw.get("variantValue") or "").strip() or None,
        "is_one_size": bool(raw.get("isOneSize")),
    }


def load_capture(path) -> list:
    """Load and normalise all products from a capture JSON file."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    products = data.get("products", []) if isinstance(data, dict) else data
    return [item for raw in products if (item := normalize(raw))]


# --------------------------------------------------------------------------- #
# Product *detail* page parsing (gallery, attributes, variant sizes).
#
# Trendyol detail pages return real HTML to plain ``requests`` (no Cloudflare
# challenge, unlike the listing API). Two embedded sources are parsed:
#   * a JSON-LD ``ProductGroup`` block -> image gallery, sizes, colour, price
#   * a ``window._product = {... "attributes":[{key,value}] ...}`` JS blob
#     -> the real attribute key/value pairs (Kumaş Tipi, Materyal, Kalıp...)
# These functions are pure and unit-tested against an HTML fixture.
# --------------------------------------------------------------------------- #

_LDJSON_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)


def _iter_ldjson(html: str):
    """Yield every JSON-LD node (expanding top-level lists and ``@graph``)."""
    for block in _LDJSON_RE.findall(html or ""):
        try:
            data = json.loads(block.strip())
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and "@graph" in data:
            data = data["@graph"]
        for node in (data if isinstance(data, list) else [data]):
            if isinstance(node, dict):
                yield node


def _dedupe(seq):
    """Order-preserving de-duplication."""
    seen, out = set(), []
    for item in seq:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _extract_json_array(html: str, key: str):
    """Extract the JSON array that follows ``key`` via bracket matching.

    Scans from the first ``[`` after ``key`` to its matching ``]`` (string- and
    nesting-aware), then ``json.loads`` it. Returns the list or ``None``.
    """
    start = 0
    while True:
        i = html.find(key, start)
        if i < 0:
            return None
        j = html.find("[", i)
        if j < 0:
            return None
        depth, in_str, esc = 0, False, False
        for k in range(j, len(html)):
            c = html[k]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    try:
                        arr = json.loads(html[j : k + 1])  # noqa: E203
                    except json.JSONDecodeError:
                        arr = None
                    # accept only an attribute-shaped array; otherwise keep looking
                    if isinstance(arr, list) and (
                        not arr or (isinstance(arr[0], dict) and "key" in arr[0])
                    ):
                        return arr
                    break
        start = i + len(key)


def _gallery_from_image(image) -> list:
    """Pull every CDN url out of a JSON-LD ``image`` field (list/dict/str)."""
    urls = []
    nodes = image if isinstance(image, list) else [image]
    for node in nodes:
        if isinstance(node, dict):
            cu = node.get("contentUrl") or node.get("url")
            urls.extend(cu if isinstance(cu, list) else ([cu] if cu else []))
        elif isinstance(node, str):
            urls.append(node)
    return [u for u in urls if u]


_IMAGES_ARRAY_RE = re.compile(r'"images":\[(.*?)\]', re.DOTALL)


def _gallery_from_state(html: str) -> list:
    """Pull the main product gallery from the embedded ``_product`` JS state.

    JSON-LD ``contentUrl`` is empty for many products (e.g. sweatshirts) whose
    photos only live in ``"images":[...]``. The main product's array is the one
    followed shortly by ``merchantListing``/``slicingAttributes`` (recommended
    products have their own ``images`` arrays); fall back to the first if no
    anchored match is found.
    """
    def decode(inside):
        try:
            arr = json.loads("[" + inside + "]")
        except json.JSONDecodeError:
            return []
        return [u for u in arr if isinstance(u, str) and "dsmcdn.com" in u]

    first = None
    for m in _IMAGES_ARRAY_RE.finditer(html or ""):
        urls = decode(m.group(1))
        if not urls:
            continue
        if first is None:
            first = urls
        tail = html[m.end():m.end() + 280]
        if "merchantListing" in tail or "slicingAttributes" in tail:
            return urls
    return first or []


def parse_detail(html: str) -> dict:
    """Parse a Trendyol product detail page into enrichment fields."""
    result = {
        "name": None, "gallery": [], "attributes": [],
        "sizes": [], "color": None, "price": None,
    }
    for node in _iter_ldjson(html):
        if node.get("@type") not in ("Product", "ProductGroup"):
            continue
        result["name"] = (node.get("name") or "").strip() or None
        result["color"] = (node.get("color") or "").strip() or None
        result["gallery"] = _gallery_from_image(node.get("image"))

        sizes = []
        for variant in node.get("hasVariant") or []:
            if isinstance(variant, dict):
                size = variant.get("size")
                sizes.extend(size if isinstance(size, list) else ([size] if size else []))
        result["sizes"] = _dedupe(s.strip() for s in sizes if isinstance(s, str) and s.strip())

        offers = node.get("offers") or {}
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        result["price"] = _decimal(offers.get("price")) if isinstance(offers, dict) else None
        break

    # Gallery: union JSON-LD images with the embedded _product.images state
    # (the latter is the only source for many products, e.g. sweatshirts).
    result["gallery"] = _dedupe(
        hi_res(u) for u in [*result["gallery"], *_gallery_from_state(html)] if u
    )

    arr = _extract_json_array(html, '"attributes":')
    for a in arr or []:
        if not isinstance(a, dict):
            continue
        name = ((a.get("key") or {}).get("name") or "").strip()
        value = ((a.get("value") or {}).get("name") or "").strip()
        if name and value:
            result["attributes"].append((name, value))
    return result


# Attribute label -> phrase builder for the auto-generated blurb.
def _clause(value, suffix, keyword):
    return value if keyword in value.lower() else f"{value.lower()} {suffix}"


def build_description(title: str, attributes) -> str:
    """Compose a short Turkish product blurb from the attribute pairs.

    Factual (built only from real attributes) with a light brand closer; returns
    "" when there is nothing meaningful to say.
    """
    attrs = {n.strip().lower(): v.strip() for n, v in attributes if n and v}

    kumas, materyal = attrs.get("kumaş tipi"), attrs.get("materyal")
    if kumas and materyal:
        lead = f"{kumas} {materyal.lower()} kumaş yapısı"
    elif materyal:
        lead = f"{materyal} kumaş yapısı"
    elif kumas:
        lead = f"{kumas} kumaş yapısı"
    else:
        lead = ""

    details = []
    for key, suffix, keyword in (
        ("kalıp", "kalıp", "kalıp"),
        ("bel", "bel", "bel"),
        ("desen", "desen", "desen"),
        ("yaka", "yaka", "yaka"),
        ("kol boyu", "kol", "kol"),
        ("boy", "boy", "boy"),
        ("paça tipi", "paça", "paça"),
    ):
        if attrs.get(key):
            details.append(_clause(attrs[key], suffix, keyword))
    details = details[:3]

    if lead and details:
        body = f"{lead}; {', '.join(details)} detaylarıyla öne çıkar."
    elif lead:
        body = f"{lead} ile günlük kullanıma uygun bir parça."
    elif details:
        body = f"{', '.join(details)} detaylarıyla öne çıkan bir parça."
    else:
        return ""

    text = f"{body} Abruzzo koleksiyonunun modern ve zamansız çizgisini yansıtır."
    return text[0].upper() + text[1:]
