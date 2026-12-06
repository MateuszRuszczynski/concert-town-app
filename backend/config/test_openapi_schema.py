import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import SimpleTestCase


class OpenApiSchemaTests(SimpleTestCase):
    def test_schema_generates_without_warnings_or_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "schema.yml"
            call_command("spectacular", "--validate", "--fail-on-warn", "--file", str(target))
            self.assertGreater(target.stat().st_size, 0)

    def test_schema_documents_bearer_authentication(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "schema.yml"
            call_command("spectacular", "--file", str(target))
            self.assertIn("jwtAuth", target.read_text())
