"""[INPUT]: Synthetic receipts and deterministic clock.
[OUTPUT]: Freshness and provenance regression checks.
[POS]: Tests of the monitored data boundary.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.now = dt.datetime(2026, 12, 13, tzinfo=dt.timezone.utc)
        self.source = dict(source_id="chapter", canonical_url="https://www.uscis.gov/test",
                           identity_terms=["Chapter 5"], format="html")
        raw = b"<html>Chapter 5</html>"
        (self.root / "chapter.bin").write_bytes(raw)
        self.entry = dict(url=self.source["canonical_url"], sha256=hashlib.sha256(raw).hexdigest(),
                          retrieved_at="2026-12-12T23:00:00Z", content_type="text/html")

    def read(self, **changes):
        (self.root / "receipt.json").write_text(json.dumps({"chapter": self.entry | changes}))
        return monitor.observed(self.source, self.root, self.now)

    def test_registered_acquisition_boundaries(self):
        sources = monitor.load_manifest()
        hosts = {monitor.urllib.parse.urlsplit(source["canonical_url"]).hostname
                 for source in sources if monitor.uses_relay(source)}
        self.assertEqual(hosts, {"www.uscis.gov", "www.justice.gov"})

    def test_only_volatile_drupal_ids_are_ignored(self):
        first = b'<div class="block js-view-dom-id-' + b"a"*64 + b'">Text</div>'
        second = first.replace(b"a"*64, b"b"*64)
        self.assertTrue(monitor.only_view_ids_changed(first, second))
        self.assertFalse(monitor.only_view_ids_changed(first, second.replace(b"Text", b"Law")))
        self.assertFalse(monitor.only_view_ids_changed(first, second.replace(b"block", b"other")))

    def test_preserve_capture_time(self):
        self.assertEqual(self.read()[2], self.entry["retrieved_at"])

    def test_stale_or_future(self):
        for value in ("2026-12-12T00:00:00Z", "2026-12-13T00:00:01Z"):
            with self.assertRaisesRegex(monitor.SourceError, "stale or future"):
                self.read(retrieved_at=value)

    def test_wrong_source_or_hash(self):
        for change in (dict(url="https://example.org/"), dict(sha256="0"*64)):
            with self.assertRaisesRegex(monitor.SourceError, "mismatch"):
                self.read(**change)

    def test_missing_file(self):
        (self.root / "chapter.bin").unlink()
        with self.assertRaises(monitor.SourceError):
            self.read()
