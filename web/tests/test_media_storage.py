"""Check private storage with real multipart uploads and no customer files."""
import os
from pathlib import Path
from stat import S_IMODE
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile, TemporaryUploadedFile
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import Resolver404, resolve


class MediaStorageTests(SimpleTestCase):
    def test_private_media_is_separate_from_public_assets(self):
        root = settings.BASE_DIR.parent / "data" / "media"
        self.assertEqual(Path(default_storage.location), root)
        self.assertFalse(root.is_relative_to(settings.STATIC_ROOT))
        self.assertEqual(Path(staticfiles_storage.location), settings.STATIC_ROOT)
        self.assertEqual(staticfiles_storage.file_permissions_mode, 0o644)
        with self.assertRaises(Resolver404):
            resolve(default_storage.url("private/example.txt"))

    def test_nested_upload_replace_and_delete(self):
        with TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=Path(tmp) / "media"):
            name = "private/nested/example.txt"
            for limit, content in ((4096, b"original"), (1, b"replacement")):
                with self.subTest(limit=limit), override_settings(FILE_UPLOAD_MAX_MEMORY_SIZE=limit):
                    upload = SimpleUploadedFile("example.txt", content)
                    request = RequestFactory().post("/", {"file": upload})
                    self.addCleanup(request.close)
                    incoming = request.FILES["file"]
                    self.assertEqual(isinstance(incoming, TemporaryUploadedFile), limit == 1)
                    self.assertEqual(default_storage.save(name, incoming), name)
                    path = Path(default_storage.path(name))
                    self.assertEqual(path.read_bytes(), content)
                    if os.name == "posix":
                        self.assertEqual(S_IMODE(path.stat().st_mode), 0o600)
                        for folder in (path.parent, path.parent.parent, settings.MEDIA_ROOT):
                            self.assertEqual(S_IMODE(folder.stat().st_mode), 0o700)
                    default_storage.delete(name)
                    self.assertFalse(default_storage.exists(name))

    def test_rejects_paths_outside_media(self):
        with self.assertRaises(SuspiciousFileOperation):
            default_storage.path("../outside.txt")
