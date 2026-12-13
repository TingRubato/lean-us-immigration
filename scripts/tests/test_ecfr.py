"""[INPUT]: Synthetic eCFR API records and XML.
[OUTPUT]: Offline tracker regression tests.
[POS]: Tests for ecfr.py extraction and archival paths.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ecfr


XML = b'''<?xml version="1.0"?><DIV5 N="204"><DIV8 N="204.5"><HEAD>204.5</HEAD><P>A</P></DIV8><DIV8 N="204.12"><HEAD>204.12</HEAD><P>B</P></DIV8></DIV5>'''
STATUS = {"up_to_date_as_of": "2026-12-10", "latest_issue_date": "2026-12-07"}
HISTORY = [{"identifier": "204.5", "date": "2024-04-01", "issue_date": "2024-04-01", "type": "section"}]


class EcfrTests(unittest.TestCase):
    def test_extracts_only_tracked_sections(self):
        found = ecfr.extract_sections(XML)
        self.assertEqual(set(found), {"204.5", "204.12"})
        self.assertIn(b'N="204.5"', found["204.5"])

    def test_rejects_missing_section(self):
        with self.assertRaises(ecfr.EcfrError):
            ecfr.extract_sections(b'<?xml version="1.0"?><DIV5><DIV8 N="204.5"/></DIV5>')

    def test_store_validate_and_report_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(ecfr, "ROOT", root), patch.object(ecfr, "STORE", root / "data/ecfr"):
                first, previous, change = ecfr.store("204.5", ecfr.extract_sections(XML)["204.5"], STATUS, HISTORY, "https://example.test", "2026-01-01T00:00:00Z")
                self.assertIsNone(previous)
                self.assertIsNone(change)
                ecfr.validate_record(first)
                second, previous, change = ecfr.store("204.5", ecfr.extract_sections(XML.replace(b">A<", b">Changed<"))["204.5"], STATUS, HISTORY, "https://example.test", "2026-01-02T00:00:00Z")
                self.assertEqual(previous.sha256, first.sha256)
                self.assertEqual(change["status"], "pending_human_review")
                self.assertTrue((root / "data/ecfr/reports").is_dir())
                self.assertNotEqual(first.sha256, second.sha256)

    def test_rejects_tampered_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(ecfr, "ROOT", root), patch.object(ecfr, "STORE", root / "data/ecfr"):
                record, _, _ = ecfr.store("204.5", ecfr.extract_sections(XML)["204.5"], STATUS, HISTORY, "https://example.test", "2026-01-01T00:00:00Z")
                (root / record.content_path).write_bytes(b"tampered")
                with self.assertRaises(ecfr.EcfrError):
                    ecfr.validate_record(record)

    def test_history_paginates_and_filters(self):
        page_one = {"content_versions": [], "meta": {"total_pages": "2"}}
        page_two = {"content_versions": [HISTORY[0], {"identifier": "204.12", "date": "2016-12-23", "issue_date": "2016-12-23", "type": "section"}], "meta": {"total_pages": "2"}}
        with patch.object(ecfr, "request_json", side_effect=[page_one, page_two]):
            found = ecfr.section_history()
        self.assertEqual(found["204.5"], HISTORY)
        self.assertEqual(len(found["204.12"]), 1)


if __name__ == "__main__":
    unittest.main()
