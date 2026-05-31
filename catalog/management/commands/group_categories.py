"""Group the flat category list under parent categories (idempotent).

The catalog was imported as ten flat top-level categories, which overflow the
header. This command creates the 'Üst Giyim' and 'Alt Giyim' parent categories
and re-parents the existing ones beneath them, so the navigation can show a tidy
dropdown menu. Standalone categories (Elbise & Tulum, Bebek & Çocuk, Diğer) stay
at the top level; only their display order is normalised.

Re-runnable: existing categories are matched by slug, and only ``parent`` and
``order`` are updated — products are never moved.

    python manage.py group_categories
    python manage.py group_categories --dry-run
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import Category

# parent slug -> (display name, order, [child slugs in display order])
GROUPS = {
    "ust-giyim": ("Üst Giyim", 10, ["sweatshirt", "kazak-triko", "bluz-gomlek", "tisort", "atlet-bustiyer"]),
    "alt-giyim": ("Alt Giyim", 20, ["pantolon", "tayt"]),
}
# standalone top-level categories -> display order (kept parentless)
STANDALONE = {
    "elbise-tulum": 30,
    "bebek-cocuk": 40,
    "diger": 90,
}


class Command(BaseCommand):
    help = "Group flat categories under parent categories for the nav dropdown."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report without writing")

    def handle(self, *args, **opts):
        dry = opts["dry_run"]
        if dry:
            self.stdout.write("DRY-RUN — değişiklik yazılmayacak.\n")
        with transaction.atomic():
            for pslug, (pname, porder, child_slugs) in GROUPS.items():
                parent = self._ensure_parent(pslug, pname, porder, dry)
                for order, cslug in enumerate(child_slugs, 1):
                    self._reparent(cslug, parent, order, dry)
            for sslug, sorder in STANDALONE.items():
                self._normalise_standalone(sslug, sorder, dry)
        if not dry:
            self.stdout.write(self.style.SUCCESS("Gruplama tamam."))

    # ------------------------------------------------------------------ #
    def _ensure_parent(self, slug, name, order, dry):
        parent = Category.objects.filter(slug=slug).first()
        if parent is None:
            self.stdout.write(self.style.SUCCESS(f"+ üst kategori: {name} ({slug})"))
            if dry:
                return None
            return Category.objects.create(name=name, slug=slug, order=order, is_active=True)
        # exists — make sure it is an active, ordered top-level category
        if not dry:
            changed = []
            if parent.parent_id is not None:
                parent.parent = None
                changed.append("parent")
            if parent.order != order:
                parent.order = order
                changed.append("order")
            if not parent.is_active:
                parent.is_active = True
                changed.append("is_active")
            if changed:
                parent.save(update_fields=changed)
        return parent

    def _reparent(self, slug, parent, order, dry):
        child = Category.objects.filter(slug=slug).first()
        if child is None:
            self.stderr.write(self.style.WARNING(f"  ! bulunamadı, atlandı: {slug}"))
            return
        parent_name = parent.name if parent else "(yeni üst kategori)"
        self.stdout.write(f"  {child.name} → {parent_name} (sıra {order})")
        if dry or parent is None:
            return
        if child.parent_id != parent.id or child.order != order:
            child.parent = parent
            child.order = order
            child.save(update_fields=["parent", "order"])

    def _normalise_standalone(self, slug, order, dry):
        cat = Category.objects.filter(slug=slug).first()
        if cat is None:
            return
        self.stdout.write(f"  {cat.name} → üst seviye (sıra {order})")
        if dry:
            return
        changed = []
        if cat.parent_id is not None:
            cat.parent = None
            changed.append("parent")
        if cat.order != order:
            cat.order = order
            changed.append("order")
        if changed:
            cat.save(update_fields=changed)
