"""[INPUT]: Synthetic eCFR API records and XML.
[OUTPUT]: Offline tracker regression tests.
[POS]: Tests for ecfr.py extraction and archival paths.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import io
import sys
import tempfile
import urllib.error
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ecfr


XML = b'''<?xml version="1.0"?><DIV5 N="204"><DIV8 N="204.5"><HEAD>204.5 Petitions for employment-based immigrants.</HEAD><P>A</P></DIV8><DIV8 N="204.12"><HEAD>204.12 medically underserved area or VA facility</HEAD><P>B</P></DIV8></DIV5>'''
SECTION_XML = {
    section: ecfr.extract_sections(XML)[section] for section in ecfr.SECTIONS
}
STATUS = {"up_to_date_as_of": "2026-12-10", "latest_issue_date": "2026-12-07"}
HISTORY = [{"identifier": "204.5", "date": "2024-04-01", "issue_date": "2024-04-01", "type": "section"}]


class EcfrTests(unittest.TestCase):
    def test_retries_transient_xml_failure_with_bounded_backoff(self):
        class Response:
            status = 200
            headers = {}

            def geturl(self):
                return "https://example.test/document.xml"

            def read(self):
                return b'<?xml version="1.0"?>' + b"x" * 1024

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        failure = urllib.error.HTTPError("https://example.test/document.xml", 503, "down", {}, None)
        opener = unittest.mock.Mock(side_effect=[failure, failure, Response()])
        sleeps = []
        self.assertEqual(
            len(ecfr.request_xml("https://example.test/document.xml", opener=opener, sleeper=sleeps.append)), 1045)
        self.assertEqual(opener.call_count, 3)
        self.assertEqual(sleeps, [1, 2])

    def test_does_not_retry_nontransient_xml_failure(self):
        failure = urllib.error.HTTPError("https://example.test/document.xml", 404, "missing", {}, None)
        opener = unittest.mock.Mock(side_effect=failure)
        with self.assertRaisesRegex(ecfr.EcfrError, "HTTP Error 404"):
            ecfr.request_xml("https://example.test/document.xml", opener=opener, sleeper=lambda _delay: self.fail())
        self.assertEqual(opener.call_count, 1)

    def test_falls_back_to_same_date_section_xml_with_provenance(self):
        currency_date = "2026-12-10"
        part_url = f"{ecfr.API}/full/{currency_date}/title-8.xml?part=204"

        def request(url):
            if url == part_url:
                raise ecfr.EcfrTransientError("part unavailable")
            for section in ecfr.SECTIONS:
                if url == f"{part_url}&section={section}":
                    return SECTION_XML[section]
            self.fail(f"unexpected URL: {url}")

        with patch.object(ecfr, "request_xml", side_effect=request):
            sections = ecfr.fetch_sections(currency_date)
        self.assertEqual(set(sections), set(ecfr.SECTIONS))
        for section, (payload, source_url) in sections.items():
            self.assertIn(f"section={section}", source_url)
            self.assertEqual(ecfr.extract_section(payload, section), payload)

    def test_section_fallback_fails_closed(self):
        with patch.object(ecfr, "request_xml", side_effect=ecfr.EcfrTransientError("unavailable")):
            with self.assertRaisesRegex(ecfr.EcfrTransientError, "section fallback failed for 204.5"):
                ecfr.fetch_sections("2026-12-10")

    def test_outage_requires_matching_live_histories_and_intact_archives(self):
        histories = {s: [dict(HISTORY[0], identifier=s)] for s in ecfr.SECTIONS}
        with (tempfile.TemporaryDirectory() as folder,
              patch.object(ecfr, "ROOT", Path(folder)),
              patch.object(ecfr, "STORE", Path(folder) / "data/ecfr"),
              patch.object(sys, "stderr", new_callable=io.StringIO) as errors,
              patch.object(ecfr, "title_status", return_value=STATUS),
              patch.object(ecfr, "section_history", return_value=histories),
              patch.object(ecfr, "fetch_sections", side_effect=ecfr.EcfrTransientError("timeout"))):
            self.assertEqual(ecfr.run(False), 2)
            for section in ecfr.SECTIONS:
                ecfr.store(section, SECTION_XML[section], STATUS, histories[section], "https://example.test")
            with patch.object(ecfr, "store") as store:
                self.assertEqual(ecfr.run(False), 0)
                store.assert_not_called()
                self.assertIn("::warning::No fresh eCFR XML", errors.getvalue())
            histories["204.12"].append(HISTORY[0])
            self.assertEqual(ecfr.run(False), 2)
            histories["204.12"].pop()
            (ecfr.ROOT / ecfr.latest("204.5").content_path).write_bytes(b"broken")
            self.assertEqual(ecfr.run(False), 2)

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

    def test_store_ignores_trailing_whitespace_only_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(ecfr, "ROOT", root), patch.object(ecfr, "STORE", root / "data/ecfr"):
                payload = ecfr.extract_sections(XML)["204.5"]
                first, _, _ = ecfr.store("204.5", payload, STATUS, HISTORY, "https://example.test", "2026-01-01T00:00:00Z")
                second, previous, change = ecfr.store("204.5", payload + b"\n  ", STATUS, HISTORY, "https://example.test", "2026-01-02T00:00:00Z")
                self.assertEqual(second, first)
                self.assertEqual(previous, first)
                self.assertIsNone(change)

    def test_rejects_tampered_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(ecfr, "ROOT", root), patch.object(ecfr, "STORE", root / "data/ecfr"):
                record, _, _ = ecfr.store("204.5", ecfr.extract_sections(XML)["204.5"], STATUS, HISTORY, "https://example.test", "2026-01-01T00:00:00Z")
                (root / record.content_path).write_bytes(b"tampered")
                with self.assertRaises(ecfr.EcfrError):
                    ecfr.validate_record(record)

    def test_rejects_section_without_required_heading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = b'<?xml version="1.0"?><DIV8 N="204.5"><HEAD>204.5</HEAD></DIV8>'
            with patch.object(ecfr, "ROOT", root), patch.object(ecfr, "STORE", root / "data/ecfr"):
                record, _, _ = ecfr.store("204.5", payload, STATUS, HISTORY, "https://example.test", "2026-01-01T00:00:00Z")
                with self.assertRaises(ecfr.EcfrError):
                    ecfr.validate_record(record)

    def test_history_only_revision_and_prior_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(ecfr, "ROOT", root), patch.object(ecfr, "STORE", root / "data/ecfr"), \
                 patch.object(ecfr, "SECTIONS", ("204.5",)):
                payload = ecfr.extract_sections(XML)["204.5"]
                initial, _, _ = ecfr.store("204.5", payload, STATUS, HISTORY, "https://example.test",
                                            "2026-12-11T00:00:00Z")
                revised = [dict(HISTORY[0], issue_date="2026-12-01")]
                _, _, change = ecfr.store("204.5", payload, STATUS, revised, "https://example.test",
                                          "2026-12-12T00:00:00Z")
                self.assertIn("version_history", change["hints"])
                self.assertEqual(ecfr.run(check_only=True), 0)
                (root / initial.content_path).write_bytes(payload.replace(b">A<", b">B<"))
                with patch("sys.stderr"):
                    self.assertEqual(ecfr.run(check_only=True), 2)

    def test_history_paginates_and_filters(self):
        page_one = {"content_versions": [], "meta": {"total_pages": "2"}}
        page_two = {"content_versions": [HISTORY[0], {"identifier": "204.12", "date": "2016-12-23", "issue_date": "2016-12-23", "type": "section"}], "meta": {"total_pages": "2"}}
        with patch.object(ecfr, "request_json", side_effect=[page_one, page_two]):
            found = ecfr.section_history()
        self.assertEqual(found["204.5"], HISTORY)
        self.assertEqual(len(found["204.12"]), 1)

    def test_rejects_title_during_import(self):
        response = {"meta": {"import_in_progress": True}, "titles": [{"number": 8, **STATUS}]}
        with patch.object(ecfr, "request_json", return_value=response):
            with self.assertRaisesRegex(ecfr.EcfrError, "import in progress"):
                ecfr.title_status()


if __name__ == "__main__":
    unittest.main()
