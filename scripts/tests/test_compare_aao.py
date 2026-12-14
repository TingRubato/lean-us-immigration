"""[INPUT]: Synthetic attributed AAO findings and controlled public fact tags.
[OUTPUT]: Regression tests for review-candidate retrieval.
[POS]: Ensures comparison output remains bounded to source-supported inputs.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compare_aao


def row(name, importance="not_established", positioning="established"):
    def finding(status, page):
        return {"status": status, "page": page, "attribution": "current_aao"}
    return {
        "document": name,
        "sha256": "a" * 64,
        "method": "dhanasar_reasoning_v1",
        "findings": {
            "substantial_merit": finding("not_established", 2),
            "national_importance": finding(importance, 3),
            "well_positioned": finding(positioning, 4),
            "balancing": None,
        },
        "ambiguous": [],
        "indicators": [],
    }


class ComparisonTests(unittest.TestCase):
    def test_same_tags_and_different_attributed_finding_form_candidate(self):
        pairs = compare_aao.candidates(
            [row("JAN012026_01B5203.pdf"), row("JAN022026_01B5203.pdf", "established")],
            {"JAN012026_01B5203.pdf": ["healthcare", "employment"],
             "JAN022026_01B5203.pdf": ["healthcare", "employment"]},
        )
        self.assertEqual(pairs[0]["different_findings"], ["national_importance"])
        self.assertEqual(pairs[0]["shared_tags"], ["employment", "healthcare"])

    def test_one_shared_tag_does_not_form_candidate(self):
        pairs = compare_aao.candidates(
            [row("JAN012026_01B5203.pdf"), row("JAN022026_01B5203.pdf", "established")],
            {"JAN012026_01B5203.pdf": ["healthcare"],
             "JAN022026_01B5203.pdf": ["healthcare", "employment"]},
        )
        self.assertEqual(pairs, [])

    def test_same_findings_do_not_form_candidate(self):
        pairs = compare_aao.candidates(
            [row("JAN012026_01B5203.pdf"), row("JAN022026_01B5203.pdf")],
            {"JAN012026_01B5203.pdf": ["healthcare", "employment"],
             "JAN022026_01B5203.pdf": ["healthcare", "employment"]},
        )
        self.assertEqual(pairs, [])

    def test_unknown_or_prior_attribution_is_rejected(self):
        first = row("JAN012026_01B5203.pdf")
        first["findings"]["national_importance"]["attribution"] = "reported_prior_finding"
        with self.assertRaisesRegex(compare_aao.ComparisonError, "Invalid finding"):
            compare_aao.candidates([first], {"JAN012026_01B5203.pdf": []})

    def test_indicator_mode_requires_page_cited_shared_indicators(self):
        first = row("JAN012026_01B5203.pdf")
        second = row("JAN022026_01B5203.pdf", "established")
        indicators = [
            {"name": "business_plan", "page": 2, "attribution": "document_mention"},
            {"name": "expert_opinion", "page": 3, "attribution": "document_mention"},
        ]
        first["indicators"] = indicators
        second["indicators"] = [{**indicator, "page": indicator["page"] + 2} for indicator in indicators]
        pairs = compare_aao.candidates([first, second], mode="indicators")
        self.assertEqual(pairs[0]["mode"], "indicators")
        self.assertEqual(pairs[0]["left_indicator_pages"], {"business_plan": 2, "expert_opinion": 3})

    def test_indicator_without_page_is_rejected(self):
        first = row("JAN012026_01B5203.pdf")
        first["indicators"] = [{"name": "business_plan", "page": None, "attribution": "current_aao"}]
        with self.assertRaisesRegex(compare_aao.ComparisonError, "Invalid indicator"):
            compare_aao.candidates([first], mode="indicators")

    def test_reserved_finding_does_not_form_difference(self):
        first = row("JAN012026_01B5203.pdf")
        second = row("JAN022026_01B5203.pdf")
        first["findings"]["national_importance"]["status"] = "reserved"
        pairs = compare_aao.candidates(
            [first, second],
            {"JAN012026_01B5203.pdf": ["healthcare", "employment"],
             "JAN022026_01B5203.pdf": ["healthcare", "employment"]},
        )
        self.assertEqual(pairs, [])

    def test_unknown_tagged_document_is_rejected(self):
        with self.assertRaisesRegex(compare_aao.ComparisonError, "unknown"):
            compare_aao.candidates([row("JAN012026_01B5203.pdf")], {"MISSING.pdf": []})

    def test_csv_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pairs.csv"
            compare_aao.write_csv(path, [])
            with self.assertRaises(FileExistsError):
                compare_aao.write_csv(path, [])


if __name__ == "__main__":
    unittest.main()
