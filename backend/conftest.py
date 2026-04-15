"""
Root-level pytest configuration.

Sets MEDIA_DIR and DATABASE_URL to temporary paths before any app modules are
imported, so tests can run outside Docker without needing /app/* paths.
"""
import os
import tempfile

# Must happen before app.main is imported (which mounts the media directory)
if "MEDIA_DIR" not in os.environ:
    _tmp = tempfile.mkdtemp(prefix="ai_tv_studio_media_")
    os.environ["MEDIA_DIR"] = _tmp

# Use in-memory SQLite for the app-level DB; individual test fixtures override
# the session via dependency injection, but this prevents startup errors.
if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = "sqlite://"
