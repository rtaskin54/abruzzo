"""Guards on the Render Blueprint (render.yaml) for the Demo deploy.

Parsed line-by-line on purpose: the file is flat enough, and it avoids pulling
PyYAML into requirements just for this.
"""
import re

from django.conf import settings
from django.test import TestCase, override_settings

BLUEPRINT = settings.BASE_DIR / "render.yaml"


def blueprint_lines():
    return BLUEPRINT.read_text(encoding="utf-8").splitlines()


def service_value(key):
    """Value of an indented `key:` inside the services block (first match)."""
    pattern = re.compile(rf"^\s+{re.escape(key)}:\s*(\S+)")
    for line in blueprint_lines():
        match = pattern.match(line)
        if match:
            return match.group(1)
    return None


class RenderBlueprintTests(TestCase):
    @override_settings(BASIC_AUTH_PASSWORD="gizli-demo")
    def test_health_check_path_passes_basic_auth(self):
        # Render's health checker sends no credentials; a 401 would mark
        # every deploy as failed.
        path = service_value("healthCheckPath")
        self.assertIsNotNone(path)
        self.assertEqual(self.client.get(path).status_code, 200)

    def test_no_render_postgres_database(self):
        # The database lives on Neon, not Render Postgres.
        self.assertFalse(
            any(line.startswith("databases:") for line in blueprint_lines())
        )
        self.assertNotIn("fromDatabase", BLUEPRINT.read_text(encoding="utf-8"))

    def test_region_matches_neon(self):
        self.assertEqual(service_value("region"), "frankfurt")

    def test_service_name(self):
        self.assertEqual(service_value("name"), "abruzzo-demo")

    def test_service_deploys_from_main(self):
        # The Blueprint was created on feat/yeni-demo and Render can't change a
        # Blueprint's branch; without `branch:` the service follows that branch.
        self.assertEqual(service_value("branch"), "main")
