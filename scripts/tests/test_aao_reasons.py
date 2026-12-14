"""[INPUT]: Synthetic AAO PDF text and decision provenance.
[OUTPUT]: Regression tests for page citations and attribution boundaries.
[POS]: Protects the separate Dhanasar reasoning enrichment pipeline.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import aao_reasons


class ReasonTests(unittest.TestCase):
    def record(self, raw: bytes, proceeding: str = "appeal"):
        return {"document": "JAN012025_01B5203.pdf", "sha256": hashlib.sha256(raw).hexdigest(),
                "proceeding": proceeding}

    def extract(self, text: str):
        raw = b"official pdf"
        with patch("aao_reasons.subprocess.run", return_value=Mock(stdout=text.encode())):
            return aao_reasons.extract_reasons(self.record(raw), raw)

    def test_current_finding_carries_a_page(self):
        result = self.extract(
            "The record includes evidence.\fWe agree that the Petitioner has not established the "
            "national importance of the proposed endeavor."
        )
        finding = result["findings"]["national_importance"]
        self.assertEqual(finding, {"status": "not_established", "page": 2, "attribution": "current_aao"})

    def test_prior_finding_stays_ambiguous(self):
        result = self.extract(
            "USCIS found that the Petitioner has not established the national importance of the proposed endeavor."
        )
        self.assertIsNone(result["findings"]["national_importance"])
        self.assertEqual(result["ambiguous"], [{"prong": "national_importance", "page": 1,
                                                  "reason": "reported_prior_finding"}])

    def test_unattributed_finding_stays_ambiguous(self):
        result = self.extract("The Petitioner has not demonstrated that she is well positioned to advance the endeavor.")
        self.assertIsNone(result["findings"]["well_positioned"])
        self.assertEqual(result["ambiguous"][0]["reason"], "unattributed")

    def test_each_prong_has_its_own_page(self):
        result = self.extract(
            "We conclude that the Petitioner has not established substantial merit.\f"
            "We find that the Petitioner has not demonstrated that she is well positioned to advance the endeavor.\f"
            "Upon review, we conclude that the Petitioner has not established that waiving the job offer would be beneficial to the United States."
        )
        self.assertEqual(result["findings"]["substantial_merit"]["page"], 1)
        self.assertEqual(result["findings"]["well_positioned"]["page"], 2)
        self.assertEqual(result["findings"]["balancing"]["page"], 3)

    def test_positive_and_reserved_holdings_are_distinct(self):
        result = self.extract(
            "We conclude that the Petitioner has established substantial merit.\f"
            "We reserve our opinion as to the second prong and third prong."
        )
        self.assertEqual(result["findings"]["substantial_merit"]["status"], "established")
        self.assertEqual(result["findings"]["well_positioned"]["status"], "reserved")
        self.assertEqual(result["findings"]["balancing"]["status"], "reserved")

    def test_current_attribution_does_not_cross_sentence_boundary(self):
        result = self.extract(
            "USCIS found that the Petitioner has not established the national importance of the proposed endeavor. "
            "We review the record de novo."
        )
        self.assertIsNone(result["findings"]["national_importance"])

    def test_positive_merit_and_negative_importance_in_one_sentence(self):
        result = self.extract(
            "We agree that the Petitioner has shown that her proposed endeavor is of substantial merit, "
            "but she has not demonstrated its national importance."
        )
        self.assertEqual(result["findings"]["substantial_merit"]["status"], "established")
        self.assertEqual(result["findings"]["national_importance"]["status"], "not_established")

    def test_adoption_of_initial_findings_and_explicit_benefit(self):
        result = self.extract(
            "We agree with the Director's initial determination and conclude that the Petitioner's "
            "proposed endeavor has substantial merit as well as national importance.\f"
            "We conclude that he offers contributions of such value that, on balance, "
            "they would benefit the United States."
        )
        for field in ("substantial_merit", "national_importance", "balancing"):
            self.assertEqual(result["findings"][field]["status"], "established")

    def test_indicator_records_a_document_mention(self):
        result = self.extract("The record includes a business plan.")
        self.assertEqual(result["indicators"], [{"name": "business_plan", "page": 1,
                                                  "attribution": "document_mention"}])

    def test_dispositive_negative_clause_reserves_later_prongs(self):
        result = self.extract(
            "Because we determine that the record does not establish the proposed endeavor has "
            "national importance, we need not reach and therefore reserve our opinion regarding "
            "whether the record satisfies the second and third Dhanasar prongs."
        )
        self.assertEqual(result["findings"]["national_importance"]["status"], "not_established")
        self.assertEqual(result["findings"]["well_positioned"]["status"], "reserved")
        self.assertEqual(result["findings"]["balancing"]["status"], "reserved")

    def test_negated_record_conclusion_cannot_trigger_a_positive(self):
        result = self.extract(
            "We conclude that the record does not establish the Petitioner's proposed endeavor is of "
            "national importance and therefore he is not eligible for a national interest waiver."
        )
        self.assertEqual(result["findings"]["national_importance"]["status"], "not_established")

    def test_explicit_positive_first_prong_conclusion(self):
        result = self.extract(
            "As the Petitioner has demonstrated both the substantial merit and national importance of his "
            "proposed research, he has established that he meets the first prong of the Dhanasar framework."
        )
        self.assertEqual(result["findings"]["substantial_merit"]["status"], "established")
        self.assertEqual(result["findings"]["national_importance"]["status"], "established")

    def test_bounded_positive_second_prong_conclusion(self):
        result = self.extract(
            "Accordingly, the Petitioner has demonstrated that he satisfies the second prong of the Dhanasar framework."
        )
        self.assertEqual(result["findings"]["well_positioned"]["status"], "established")

    def test_letter_positioning_and_prior_finding_are_not_current_findings(self):
        result = self.extract(
            "A letter says the Petitioner has established that she is well-positioned to advance her endeavor. "
            "SCOPS further determined that the Petitioner has established that she is well-positioned to advance it."
        )
        self.assertIsNone(result["findings"]["well_positioned"])
        self.assertEqual({item["reason"] for item in result["ambiguous"]},
                         {"unattributed", "reported_prior_finding"})

    def test_explicit_reservation_after_dispositive_first_prong(self):
        language = "We decline to reach and hereby reserve the remaining arguments under the remaining Dhanasar prongs."
        result = self.extract(
            "The Petitioner has not met the requisite first prong of the Dhanasar analytical framework. " + language
        )
        self.assertEqual(result["findings"]["well_positioned"]["status"], "reserved")
        self.assertEqual(result["findings"]["balancing"]["status"], "reserved")
        self.assertIsNone(self.extract(language)["findings"]["balancing"])

    def test_motion_has_no_merits_extraction(self):
        raw = b"official pdf"
        result = aao_reasons.extract_reasons(self.record(raw, "reconsideration"), raw)
        self.assertEqual(result["findings"], {prong: None for prong in aao_reasons.PRONGS})

    def test_hash_mismatch_fails(self):
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            aao_reasons.extract_reasons(self.record(b"expected"), b"actual")
