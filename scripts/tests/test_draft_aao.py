"""[INPUT]: Synthetic AAO records and page-cited incremental reasoning.
[OUTPUT]: Regression tests for human-review draft generation.
[POS]: Protects the boundary between generated drafts and legal publication.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import draft_aao


def record(document="JAN012026_01B5203.pdf", proceeding="appeal"):
    day = "2026-01-02" if document.startswith("JAN022026") else "2026-01-01"
    digest = "b" * 64 if document.startswith("JAN022026") else "a" * 64
    return {
        "document": document, "decision_date": day, "retrieved_at": "2026-01-02T00:00:00Z",
        "sha256": digest, "authority": "aao_non_precedent", "review_status": "pending",
        "proceeding": proceeding, "order_page": 4, "appeal": "dismissed" if proceeding == "appeal" else None,
        "reopen": None, "reconsider": None, "eb2": "unclear" if proceeding == "appeal" else None,
        "national_importance": "unclear" if proceeding == "appeal" else None,
        "prong_two": "unclear" if proceeding == "appeal" else None,
        "prong_three": "unclear" if proceeding == "appeal" else None,
        "analysis_page": None, "eb2_page": None, "first_prong": "unclear" if proceeding == "appeal" else None,
        "finding_page": None, "coding": "pattern_v1",
    }


def reason():
    return {"document": "JAN012026_01B5203.pdf", "sha256": "a" * 64,
            "method": "dhanasar_reasoning_v3", "findings": {
                "substantial_merit": None,
                "national_importance": {"status": "not_established", "page": 2, "attribution": "current_aao"},
                "well_positioned": None, "balancing": None,
            }, "ambiguous": [],
            "indicators": [{"name": "business_plan", "page": 3, "attribution": "document_mention"}]}


class DraftTests(unittest.TestCase):
    def test_page_cited_draft_is_deterministic(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "draft.md"
            draft_aao.write_drafts([record()], [reason()], path)
            text = path.read_text()
        self.assertIn("Current AAO finding: national importance — not established", text)
        self.assertIn("#page=2", text)
        self.assertIn("business plan", text)
        self.assertIn("Human review is required", text)

    def test_motion_is_metadata_only(self):
        motion = record("JAN022026_01B5203.pdf", "reopening") | {"reopen": "dismissed"}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "draft.md"
            draft_aao.write_drafts([record(), motion], [reason()], path)
            text = path.read_text()
        self.assertIn("JAN022026_01B5203.pdf", text)
        self.assertNotIn("## JAN022026_01B5203.pdf", text)

    def test_empty_batch_leaves_destination_uncreated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "draft.md"
            draft_aao.write_drafts([], [], path)
            self.assertFalse(path.exists())

    def test_unmatched_or_changed_provenance_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "draft.md"
            with self.assertRaisesRegex(ValueError, "exactly"):
                draft_aao.write_drafts([record()], [], path)
            with self.assertRaisesRegex(ValueError, "provenance"):
                draft_aao.write_drafts([record()], [reason() | {"sha256": "b" * 64}], path)


if __name__ == "__main__":
    unittest.main()
