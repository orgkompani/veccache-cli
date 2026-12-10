"""Unit tests for the SQLite vector cache."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veccache.store import Cache, content_hash, normalize


class HashTest(unittest.TestCase):
    def test_collapses_whitespace(self):
        self.assertEqual(normalize("  a \n b\t"), "a b")

    def test_tabs_and_newlines_match_spaces(self):
        self.assertEqual(normalize("a\tb\nc"), normalize("a b c"))

    def test_empty_string_normalizes_to_empty(self):
        self.assertEqual(normalize("   \n\t "), "")

    def test_hash_is_stable_across_layout(self):
        self.assertEqual(content_hash("a  b"), content_hash("a b"))

    def test_hash_separates_models(self):
        self.assertNotEqual(content_hash("a b", "m1"), content_hash("a b", "m2"))


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "cache.db"
        self.cache = Cache(self.db)

    def tearDown(self):
        self.cache.close()
        self.tmp.cleanup()

    def test_put_then_get(self):
        self.cache.put("hello world", [0.1, 0.2, 0.3])
        entry = self.cache.get("hello   world")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["vector"], [0.1, 0.2, 0.3])
        self.assertEqual(entry["dim"], 3)

    def test_missing_returns_none(self):
        self.assertIsNone(self.cache.get("never stored"))

    def test_delete_reports_presence(self):
        self.cache.put("temporary", [1.0])
        self.assertTrue(self.cache.delete("temporary"))
        self.assertFalse(self.cache.delete("temporary"))

    def test_rejects_empty_vector(self):
        with self.assertRaises(ValueError):
            self.cache.put("empty", [])

    def test_stats_counts_entries(self):
        self.cache.put("one", [0.5, 0.5])
        self.cache.put("two", [0.25, 0.75])
        self.assertEqual(self.cache.stats()["entries"], 2)

    def test_expired_entries_are_dropped(self):
        stale = Cache(self.db, ttl=-1)
        stale.put("stale", [0.9])
        self.assertIsNone(stale.get("stale"))
        stale.close()


if __name__ == "__main__":
    unittest.main()
