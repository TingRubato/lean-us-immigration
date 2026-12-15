"""[INPUT]: Synthetic B5 text and local seed rows.
[OUTPUT]: Incremental collection and exclusion regression tests.
[POS]: No network access or stored document bodies.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import aao
import collect_aao
import discover_aao


class CollectionTests(unittest.TestCase):
    def extract(self, text, procedure="Appeal of USCIS Decision"):
        body = ("Non-Precedent Decision of the Administrative Appeals Office Date: FEB. 1, 2025 "
                + procedure + " Form I-140 National Interest Waiver\f" + text)
        with patch("discover_aao.subprocess.run", return_value=Mock(stdout=body.encode())):
            return discover_aao.extract("FEB012025_01B5203.pdf", "2025-02-01", b"test", "2025-03-01T00:00:00Z")

    def test_order_alone_is_not_a_merits_finding(self):
        row = self.extract("ORDER: The appeal is dismissed.")
        self.assertEqual(row["national_importance"], "unclear")
        self.assertIsNone(row["analysis_page"])
        aao.validate([row])

    def test_separate_pages(self):
        row = self.extract("The Petitioner has not established the national importance of the endeavor.\f"
                           "The petitioner has not met the requisite first prong of Dhanasar. "
                           "ORDER: The appeal is dismissed.")
        self.assertEqual((row["finding_page"], row["analysis_page"]), (2, 3))
        aao.validate([row])

    def test_motion_discussion_is_ignored(self):
        row = self.extract("The petitioner has not met the first prong of Dhanasar. "
                           "ORDER: The motion to reopen is dismissed.", "Motion on AAO Decision")
        self.assertIsNone(row["first_prong"])
        aao.validate([row])

    def test_unknown_order(self):
        with self.assertRaisesRegex(ValueError, "order"):
            self.extract("ORDER: Unrecognized disposition.")

    def test_incremental(self):
        seed = aao.load_records()[:1]
        item = seed[0]
        new = self.extract("ORDER: The appeal is dismissed.")
        candidates = [(r["document"], r["decision_date"]) for r in (item, new, new)]
        retrieve = Mock(return_value=(b"test", new["retrieved_at"]))
        with patch("collect_aao.extract", return_value=new):
            result = collect_aao.extend(seed, candidates, retrieve)
            self.assertEqual(result, seed + [new])
            self.assertEqual(collect_aao.extend(result, candidates, retrieve), result)
        retrieve.assert_called_once()

    def test_repeated_index_is_an_error(self):
        link = b'href="' + aao.BASE.removeprefix("https://www.uscis.gov").encode() + b'2025/FEB012025_01B5203.pdf"'
        with patch("discover_aao.fetch", return_value=(link, "text/html")), patch("discover_aao.time.sleep"):
            with self.assertRaisesRegex(aao.SourceError, "repeated"):
                list(discover_aao.discover(2))

    def test_year_filter_uses_current_index_option_and_rejects_wrong_year(self):
        form = b'<select name="y"><option value="13">2025</option></select>'
        prefix = aao.BASE.removeprefix("https://www.uscis.gov").encode()
        link = b'href="' + prefix + b'2026/FEB012026_01B5203.pdf"'
        with patch("discover_aao.fetch", side_effect=[(form, "text/html"), (link, "text/html")]) as fetch:
            with patch("discover_aao.time.sleep"):
                with self.assertRaisesRegex(aao.SourceError, "year"):
                    list(discover_aao.discover(1, 2025))
        self.assertTrue(fetch.call_args.args[0]["canonical_url"].endswith("&y=13&page=0"))

    def test_year_filter_stops_on_verified_final_page(self):
        form = b'<select name="y"><option value="13">2025</option></select>'
        prefix = aao.BASE.removeprefix("https://www.uscis.gov").encode()
        final_page = (b'href="' + prefix + b'2025/FEB012025_01B5203.pdf"'
                      b'<span class="view__counter-text">1 - 1</span> of 1')
        with patch("discover_aao.fetch", side_effect=[(form, "text/html"), (final_page, "text/html")]) as fetch:
            with patch("discover_aao.time.sleep"):
                self.assertEqual(list(discover_aao.discover(3, 2025)), [("FEB012025_01B5203.pdf", "2025-02-01")])
        self.assertEqual(fetch.call_count, 2)

    def test_backfill_refuses_replacement(self):
        seed = aao.load_records()[:1]
        changed = seed[0] | {"sha256": "a" * 64}
        with patch("collect_aao.checkpoint", return_value=seed), patch("collect_aao.publish_checkpoint"):
            with tempfile.TemporaryDirectory() as directory, patch("collect_aao.STATE", Path(directory) / "state"):
                with self.assertRaisesRegex(aao.SourceError, "digest changed"):
                    collect_aao.append_backfill([changed])

    def test_incremental_reasoning_starts_after_the_pinned_scope(self):
        rows = [{"document": str(index)} for index in range(1002)]
        with tempfile.TemporaryDirectory() as root:
            destination = Path(root) / "incremental.json"
            with patch("collect_aao.collect_all") as collect:
                collect_aao.incremental_reasons(rows, destination)
        self.assertEqual(collect.call_args.args[0], rows[1000:])
        self.assertEqual(collect.call_args.args[1], destination)
        self.assertEqual(collect.call_args.args[2], collect_aao.REASONING_CHECKPOINT)

    def test_refresh_heartbeat_binds_the_published_register(self):
        seed = aao.load_records()[:1]
        published = {}

        def capture(directory, branch):
            published["branch"] = branch
            for name in ("niw.json", "incremental.json", "heartbeat.json"):
                published[name] = (directory / name).read_text()

        def reasons(_, destination):
            destination.write_text("[]\n")

        with tempfile.TemporaryDirectory() as root, patch("collect_aao.STATE", Path(root) / "state"), \
                patch("collect_aao.incremental_reasons", reasons), patch("collect_aao.publish", capture):
            collect_aao.publish_checkpoint(seed, seed, checked_at="2026-12-14T12:00:00Z")

        register = published["niw.json"].encode()
        heartbeat = json.loads(published["heartbeat.json"])
        self.assertEqual(published["branch"], "observations/aao")
        self.assertEqual(heartbeat["checked_at"], "2026-12-14T12:00:00Z")
        self.assertEqual(heartbeat["count"], 1)
        self.assertEqual(heartbeat["added"], 0)
        self.assertEqual(heartbeat["sha256"], hashlib.sha256(register).hexdigest())
