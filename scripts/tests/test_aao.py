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
