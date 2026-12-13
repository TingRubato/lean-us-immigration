"""[INPUT]: Synthetic AAO observations and Lean checker entry point.
[OUTPUT]: Regression coverage for bounded AAO-to-Lean calibration.
[POS]: Prevents outcome-driven inferences in the consistency bridge.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_aao


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(document="JAN012020_01B5203.pdf", proceeding="appeal", appeal="dismissed",
                        eb2="unclear", national_importance="not_established", prong_two="reserved",
                        prong_three="reserved", first_prong="not_established")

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


if __name__ == "__main__":
    unittest.main()
