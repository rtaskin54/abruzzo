"""Beden kutularının sabit sırası (#19).

Sıra: sayılar küçükten büyüğe, sonra tek harfli bedenler (XS S M L XL 2XL 3XL ...),
sonra ikili bedenler (S/M M/L M/XL L/XL ...), sonra STD. Tanınmayanlar en sonda, ada göre.
`Size.order` kullanılmaz: fixture'da tutarsız (S/M=0, XS=0, M=6 ...).
"""
import re

LETTERS = ["XXS", "XS", "S", "M", "L", "XL", "2XL", "3XL", "4XL", "5XL", "6XL", "7XL"]
ALIASES = {"XXL": "2XL", "XXXL": "3XL"}
STANDARD = {"STD", "STANDART", "MSTD", "TEK EBAT"}


def _letter(name):
    name = ALIASES.get(name, name)
    return LETTERS.index(name) if name in LETTERS else None


def size_sort_key(name):
    raw = (name or "").strip().upper()
    if re.fullmatch(r"\d+(?:[.,]\d+)?", raw):
        return (0, float(raw.replace(",", ".")), "")
    single = _letter(raw)
    if single is not None:
        return (1, single, "")
    parts = re.split(r"\s*[/-]\s*", raw)
    if len(parts) == 2 and None not in (_letter(parts[0]), _letter(parts[1])):
        return (2, _letter(parts[0]) * 100 + _letter(parts[1]), "")
    if raw in STANDARD:
        return (3, 0, "")
    return (4, 0, raw)


def is_standard_size(name):
    """"Standart"/"STD"/"MSTD" gerçek bir beden değildir (tek ebat)."""
    return (name or "").strip().upper() in STANDARD


def sort_variants_by_size(variants):
    return sorted(variants, key=lambda v: size_sort_key(v.size.name if v.size_id else ""))
