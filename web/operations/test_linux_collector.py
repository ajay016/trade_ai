import os
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from .publisher_setup import validate_collector


@skipUnless(os.name == "posix", "Uses the Linux central Python interpreter")
class LinuxCollectorValidationTests(SimpleTestCase):
    @patch.dict(os.environ, {
        "P2_API_ID": "1", "P2_API_HASH": "0" * 32,
        "P2_CHANNELS": '{"fixture":-1000000000011}', "P2_RETENTION_DAYS": "1",
        "P2_TERMS_REVIEWED_ON": "2026-01-01",
    })
    def test_local_subprocess_checks_allowlist_without_connecting(self):
        origin, key = "https://gateway.example.invalid", str(uuid4())
        validate_collector({-1000000000011: 1}, origin, key)
        with self.assertRaisesMessage(ValidationError, "allowlist"):
            validate_collector({-1000000000022: 1}, origin, key)
