"""[INPUT]: Synthetic appeals, motion records and reasoning checkpoints.
[OUTPUT]: Regression checks for collection priority, resume and coverage.
[POS]: Exercises the batch enrichment runner with offline fixtures.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aao_reasons import METHOD, PRONGS
from enrich_aao import analysis_order, collect_all
from monitor import SourceError


def record(day, importance="unclear", appeal="dismissed", proceeding="appeal"):
    return {"document": f"JAN0{day}2026_01B5203.pdf", "sha256": str(day) * 64,
            "national_importance": importance, "first_prong": "unclear",
            "prong_two": "unclear", "prong_three": "unclear", "eb2": "unclear",
            "appeal": appeal, "proceeding": proceeding}


def reason(row):
    return {"document": row["document"], "sha256": row["sha256"], "method": METHOD,
            "findings": dict.fromkeys(PRONGS), "ambiguous": [], "indicators": []}


class EnrichTests(unittest.TestCase):
    def test_previously_deferred_first_and_procedure_excluded(self):
        coded = record(1, importance="not_established")
        deferred = record(2)
        rows = [coded, record(3, appeal="remanded"), deferred,
                record(4, appeal=None, proceeding="reconsideration")]
        self.assertEqual(analysis_order(rows), [deferred, coded])

    def test_resume_uses_verified_checkpoint_and_writes_complete_output(self):
        first, second = record(1), record(2)
        with tempfile.TemporaryDirectory() as root:
            checkpoint = Path(root) / "checkpoint.jsonl"
            output = Path(root) / "reasons.json"
            checkpoint.write_text(json.dumps(reason(second)) + "\n")
            with patch("enrich_aao.retrieve_reason", side_effect=reason) as retrieve:
                collect_all([second, first], output, checkpoint, workers=2)
            retrieve.assert_called_once_with(first)
            self.assertEqual(json.loads(output.read_text()), [reason(first), reason(second)])

    def test_failed_retrieval_cannot_produce_complete_output(self):
        first, second = record(1), record(2)
        with tempfile.TemporaryDirectory() as root:
            checkpoint = Path(root) / "checkpoint.jsonl"
            output = Path(root) / "reasons.json"
            with patch("enrich_aao.retrieve_reason", side_effect=[reason(first), SourceError("offline")]):
                with self.assertRaisesRegex(SourceError, "1 documents"):
                    collect_all([first, second], output, checkpoint, workers=1)
            self.assertFalse(output.exists())
            self.assertEqual(json.loads(checkpoint.read_text()), reason(first))
