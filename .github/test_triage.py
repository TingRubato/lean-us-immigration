import unittest
from triage import missing


class Triage(unittest.TestCase):
    def test_manual_choices(self):
        files = [".github/workflows/verify.yml"]
        self.assertEqual(missing("fix: workflow", files, ["area:custom", "kind:custom"]), ["high-impact"])
        self.assertEqual(missing("fix: workflow", files, ["triage:skip"]), [])
        self.assertEqual(missing("fix: workflow", files, ["area:custom", "bug", "high-impact"]), [])

    def test_additive(self):
        files = [".github/triage.py"]
        labels = missing("infra: route requests", files, [])
        self.assertEqual(labels, ["area:infra", "kind:infra"])
        self.assertEqual(missing("infra: route requests", files, labels), [])
        self.assertEqual(missing("Unclassified", [], []), [])
        self.assertEqual(missing("$(touch example)", ["docs/guide.md"], []), [])

    def test_collection(self):
        self.assertEqual(missing("[Daily pipeline] Monitor official sources failed", [], []),
                         ["area:infra", "area:sources", "kind:incident"])
        self.assertEqual(missing("Review official source snapshots", ["data/snapshots/example.json"], []),
                         ["area:sources", "kind:source-review"])
        self.assertEqual(missing("[diagnostic] Review new AAO reasoning and orders", ["reports/aao/pending.md"], []),
                         ["area:aao", "kind:case-review"])
        self.assertEqual(missing("Update model", ["USImmigration/Kernel.lean"], []), ["area:lean", "high-impact"])


if __name__ == "__main__":
    unittest.main()
