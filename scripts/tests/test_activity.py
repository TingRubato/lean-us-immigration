"""[INPUT]: Synthetic time boundaries and local AAO test rows.
[OUTPUT]: Offline health and digest regression checks.
[POS]: Tests the Pages ingestion boundary.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import activity
from aao import load_records


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.rows = load_records()[:1]
        self.raw = json.dumps(self.rows).encode()
        self.now = activity.timestamp(self.rows[0]["retrieved_at"]) + timedelta(minutes=1)
        self.receipt = dict(count=1, added=0, sha256=sha256(self.raw).hexdigest(),
                            checked_at=self.now.strftime("%Y-%m-%dT%H:%M:%SZ"))

    def test_no_change_is_fresh_only_with_matching_receipt(self):
        self.assertEqual(activity.heartbeat(self.raw, self.receipt, self.now), self.rows)
        for offset in (-1, 86400):
            with self.assertRaises(ValueError):
                activity.heartbeat(self.raw, self.receipt, self.now + timedelta(seconds=offset))
        for edit in [dict(count=2), dict(added=-1), dict(sha256="a" * 64)]:
            with self.assertRaises(ValueError):
                activity.heartbeat(self.raw, self.receipt | edit, self.now)

    @patch("activity.agency", return_value=("2026-01-01T00:00:00Z", 9, ["chapter"]))
    def test_week_counts_retrieval_separately_from_decision_date(self, agency):
        row = self.rows[0]
        reasons = [dict(document=row["document"], findings={"balancing": None})]
        batch = (self.rows, self.receipt, [], reasons)
        reviews = [dict(headRefName="monitor/aao-intake", number=5),
                   dict(headRefName="unrelated", number=9)]
        result = activity.summarize(batch, self.now, reviews)
        self.assertEqual(result["week"]["new"], 1)
        self.assertEqual(len(result["reviews"]), 1)
        self.assertIn("chapter", activity.digest(result))
        self.assertEqual(activity.summarize(batch, self.now + timedelta(days=8), [])["week"]["new"], 0)
