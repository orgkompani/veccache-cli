"""Vector response cache: SQLite storage for text-to-vector lookups."""

from .store import Cache, content_hash, normalize

__all__ = ["Cache", "content_hash", "normalize"]
__version__ = "0.1.0"
