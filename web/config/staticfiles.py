"""Content-address collected assets without requiring a build for runserver."""
from django.contrib.staticfiles.storage import ManifestStaticFilesStorage, StaticFilesStorage


class VersionedStaticFilesStorage(ManifestStaticFilesStorage):
    def url_converter(self, name, hashed_files, *args, **kwargs):
        convert = super().url_converter(name, hashed_files, *args, **kwargs)

        def rewrite(match):
            # Vendored bundles (e.g. Quill) omit optional developer source maps.
            if "sourceMappingURL=" in match.group(0) and match.group("url").endswith(".map"):
                return match.group(0)
            return convert(match)

        return rewrite

    def url(self, name, force=False):
        # The country picker appends the chosen flag filename in the browser.
        # Worktrees without a collected build use the ordinary development URL.
        if name.endswith("/") or not self.hashed_files:
            return StaticFilesStorage.url(self, name)
        return super().url(name, force=force)
