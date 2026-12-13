"""[INPUT]: Synthetic source records and temporary directories.
[OUTPUT]: Offline acquisition regression tests.
[POS]: Integrity tests for monitor.py.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import json
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor


class Response:
    status = 200
    def __init__(self, payload):
        self.payload = payload
        self.headers = Message()
        self.headers["Content-Type"] = "text/html"
    def read(self): return self.payload
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def geturl(self): return "https://example.gov/law"


class MonitorTests(unittest.TestCase):
    def source(self):
        return {"source_id": "example-source", "title": "Example", "authority_type": "statute", "canonical_url": "https://example.gov/law", "jurisdiction": "United States", "supersedes": [], "review_status": "pending"}

    def test_manifest_requires_unique_https_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            path.write_text(json.dumps({"schema_version": 1, "sources": [self.source(), self.source()]}))
            with self.assertRaises(monitor.SourceError): monitor.load_manifest(path)

    def test_fetch_rejects_empty_payload(self):
        with self.assertRaises(monitor.SourceError): monitor.fetch(self.source(), lambda *_args, **_kwargs: Response(b"empty"))

    def test_integrity_check_detects_tampered_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(monitor, "ROOT", root), patch.object(monitor, "SNAPSHOTS", root / "snapshots"):
                first, _, _ = monitor.store_snapshot(self.source(), b"z" * 200, "text/plain", "2026-01-01T00:00:00Z")
                (root / first.content_path).write_bytes(b"changed")
                with self.assertRaises(monitor.SourceError): monitor.verify_snapshot_integrity(self.source())

    def test_store_creates_snapshot_then_reviewable_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(monitor, "ROOT", root), patch.object(monitor, "SNAPSHOTS", root / "snapshots"), patch.object(monitor, "CHANGES", root / "changes"), patch.object(monitor, "REPORTS", root / "reports"):
                first, previous, diff = monitor.store_snapshot(self.source(), b"x" * 200, "text/plain", "2026-01-01T00:00:00Z")
                self.assertIsNone(previous); self.assertIsNone(diff)
                second, previous, diff = monitor.store_snapshot(self.source(), b"y" * 200, "text/plain", "2026-01-02T00:00:00Z")
                self.assertEqual(previous.sha256, first.sha256)
                self.assertEqual(diff["modified_blocks"], 1)
                self.assertTrue((root / second.content_path).exists())
                self.assertEqual(len(list((root / "reports").glob("*.md"))), 1)

    def test_identical_content_does_not_add_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(monitor, "ROOT", root), patch.object(monitor, "SNAPSHOTS", root / "snapshots"):
                first, _, _ = monitor.store_snapshot(self.source(), b"z" * 200, "text/plain", "2026-01-01T00:00:00Z")
                second, previous, diff = monitor.store_snapshot(self.source(), b"z" * 200, "text/plain", "2026-01-02T00:00:00Z")
                self.assertEqual(first, second); self.assertEqual(first, previous); self.assertIsNone(diff)

    def test_store_refuses_potential_personal_identifier(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(monitor, "ROOT", root), patch.object(monitor, "SNAPSHOTS", root / "snapshots"):
                with self.assertRaises(monitor.SourceError):
                    monitor.store_snapshot(self.source(), b"public text 123-45-6789" * 20, "text/plain")


if __name__ == "__main__": unittest.main()
