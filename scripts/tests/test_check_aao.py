"""[INPUT]: Synthetic AAO observations and Lean checker entry point.
[OUTPUT]: Regression coverage for bounded AAO-to-Lean calibration.
[POS]: Prevents outcome-driven inferences in the consistency bridge.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_aao


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(document="JAN012020_01B5203.pdf", proceeding="appeal", appeal="dismissed",
                        eb2="unclear", national_importance="not_established", prong_two="reserved",
                        prong_three="reserved", first_prong="not_established", order_page=3,
                        sha256="a" * 64)

    def reason(self, row, *, field="national_importance", status=None):
        finding = {"status": status, "page": 2, "attribution": "current_aao"} if status else None
        return {
            "document": row["document"], "sha256": row["sha256"], "method": "dhanasar_reasoning_v1",
            "findings": dict.fromkeys(check_aao.FINDINGS) | {field: finding},
            "ambiguous": [], "indicators": [],
        }

    def test_explicit_importance_failure_generates_negative_witness(self):
        report = check_aao.outcome([self.row])
        self.assertEqual(len(report["negative"]), 1)
        self.assertIn("assess .insufficient", check_aao.lean_source(report))

    def test_positive_findings_generate_framework_witness(self):
        report = check_aao.outcome([self.row | dict(
            appeal="sustained", eb2="established", national_importance="established",
            prong_two="established", prong_three="established", first_prong="established",
        )])
        self.assertEqual(len(report["positive"]), 1)
        self.assertIn("framework p q", check_aao.lean_source(report))

    def test_contradictory_first_prong_is_rejected(self):
        rows = [self.row | dict(first_prong="established")]
        with self.assertRaisesRegex(check_aao.ConsistencyError, "conflict"):
            check_aao.check(rows)

    def test_unknown_findings_are_deferred(self):
        report = check_aao.outcome([self.row | dict(
            national_importance="unclear", first_prong="unclear", prong_two="unclear",
            prong_three="unclear",
        )])
        self.assertEqual(len(report["deferred"]), 1)

    def test_motion_and_remand_are_excluded(self):
        report = check_aao.outcome([
            self.row | dict(proceeding="reconsideration", appeal=None),
            self.row | dict(appeal="remanded"),
        ])
        self.assertEqual((len(report["motion"]), len(report["remand"])), (1, 1))

    def test_check_runs_lean_for_explicit_finding(self):
        with patch("check_aao.subprocess.run") as run:
            report = check_aao.check([self.row])
        self.assertEqual(report["negative"], 1)
        command = run.call_args.args[0]
        self.assertEqual(command[:3], ["lake", "env", "lean"])

    def test_scope_requires_reasoning_even_without_an_explicit_finding(self):
        with self.assertRaisesRegex(check_aao.ConsistencyError, "missing.*JAN012020"):
            check_aao.check([self.row], reasoning=[], reasoning_scope_count=1)

    def test_live_append_is_outside_pinned_scope(self):
        motion = self.row | dict(document="JAN022020_01B5203.pdf", proceeding="reconsideration", appeal=None)
        remand = self.row | dict(document="JAN032020_01B5203.pdf", appeal="remanded")
        later = self.row | dict(document="JAN042020_01B5203.pdf")
        rows = [self.row, motion, remand, later]
        with patch("check_aao.subprocess.run"):
            report = check_aao.check(rows, reasoning=[self.reason(self.row)], reasoning_scope_count=3)
        self.assertEqual(report["negative"], 2)
        for outside in (motion, remand, later):
            with self.assertRaisesRegex(check_aao.ConsistencyError, "out of scope"):
                check_aao.check(rows, reasoning=[self.reason(self.row), self.reason(outside)],
                                reasoning_scope_count=3)

    def test_report_separates_deferred_witness_from_unknown(self):
        deferred = self.row | dict(national_importance="unclear", first_prong="unclear")
        other = deferred | dict(document="JAN022020_01B5203.pdf")
        reasoning = [self.reason(deferred, field="balancing", status="not_established"), self.reason(other)]
        with tempfile.TemporaryDirectory() as directory, patch("check_aao.subprocess.run"):
            output = Path(directory) / "coverage.json"
            report = check_aao.check([deferred, other], reasoning=reasoning, reasoning_scope_count=2,
                                     reasoning_coverage_path=output)
            coverage = json.loads(output.read_text())
        self.assertEqual(report["deferred"], 2)
        self.assertEqual(coverage["analyzed_appeals"], 2)
        self.assertEqual(coverage["field_counts"]["balancing"]["unresolved"], 1)
        self.assertEqual(coverage["previously_deferred"]["by_document"],
                         {deferred["document"]: "negative_witness", other["document"]: "no_finding"})

    def test_scope_cannot_override_pdf_provenance(self):
        reason = self.reason(self.row) | {"sha256": "b" * 64}
        with self.assertRaisesRegex(check_aao.ConsistencyError, "provenance mismatch"):
            check_aao.check([self.row], reasoning=[reason], reasoning_scope_count=1)

    def test_joint_reasoning_witness_requires_affirmative_findings_and_assumes_base(self):
        reason = self.reason(self.row)
        reasons = {self.row["document"]: reason}
        for element in check_aao.FINDINGS:
            reason["findings"][element] = {"status": "established", "page": 2, "attribution": "current_aao"}
        declarations, counts = check_aao.reason_obligations([self.row], reasons)
        self.assertEqual(counts["affirmative_framework"], 1)
        self.assertIn("(hb : base p)", "\n".join(declarations))
        reason["findings"]["balancing"] = None
        self.assertEqual(check_aao.reason_obligations([self.row], reasons)[1]["affirmative_framework"], 0)


if __name__ == "__main__":
    unittest.main()
