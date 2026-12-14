"""[INPUT]: Synthetic decision metadata and mock document bytes.
[OUTPUT]: Privacy, provenance, procedure and database regression checks.
[POS]: Offline tests for aao.py.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import aao


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(document="JAN012020_01B5203.pdf", decision_date="2020-01-01",
                        retrieved_at="2021-01-01T00:00:00Z", sha256="a"*64,
                        authority="aao_non_precedent", review_status="pending",
                        proceeding="appeal", appeal="sustained", reopen=None, reconsider=None,
                        eb2="established", national_importance="established", prong_two="established",
                        prong_three="established", coding="pilot", first_prong="established", finding_page=2, analysis_page=2, order_page=3, eb2_page=1)

    def test_closed_schema(self):
        for edit in (dict(name="private"), dict(authority="precedent"), dict(review_status="binding"),
                     dict(document="../file.pdf"), dict(decision_date="2020-01-02"),
                     dict(analysis_page=4), dict(sha256="bad"), dict(reopen="granted")):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                aao.validate([self.row | edit])

    def test_duplicate_or_empty(self):
        for rows in ([], [self.row, self.row], [self.row, self.row | dict(document="JAN012020_02B5203.pdf")]):
            with self.assertRaises(ValueError):
                aao.validate(rows)

    def test_motion_merits(self):
        with self.assertRaisesRegex(ValueError, "Motion"):
            aao.validate([self.row | dict(proceeding="reopening", appeal=None, reopen="dismissed")])

    def test_other_outcomes(self):
        with sqlite3.connect(":memory:") as db:
            aao.build(db, [self.row])
            self.assertEqual(db.execute("SELECT appeal FROM decisions").fetchone(), ("sustained",))

    def test_extra_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "niw.json"
            path.touch()
            (path.parent / "raw.pdf").touch()
            with self.assertRaisesRegex(ValueError, "Only the public"):
                aao.load_records(path)

    def test_changed_document(self):
        with patch.object(aao, "fetch", return_value=(b"changed", "application/pdf")):
            with self.assertRaisesRegex(aao.SourceError, "changed"):
                aao.verify_remote(self.row)


class CaseStoryTests(unittest.TestCase):
    def test_story_provenance_and_coverage(self):
        from build_pages import validated_stories

        name = "JAN012020_01B5203.pdf"
        finding = {"status": "established", "page": 2}
        reasons = {name: {"findings": {"well_positioned": finding}, "sha256": "a" * 64}}
        story = dict(title="Example", theme="Research", work="Study", evidence="Letters",
                     reasoning="Corroboration", pages=[2], date="2020-01-01", orderPage=3,
                     order="sustained", status="established", sha256="a" * 64)
        self.assertEqual(validated_stories({name: story}, reasons)[name], story)
        with self.assertRaises(ValueError):
            validated_stories({}, reasons)
        for edit in [dict(pages=[1]), dict(pages=[2, 4]), dict(date="2020-02-01"),
                     dict(sha256="b" * 64), dict(status="not_established"), dict(raw="text"),
                     dict(reasoning="")]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                validated_stories({name: story | edit}, reasons)
