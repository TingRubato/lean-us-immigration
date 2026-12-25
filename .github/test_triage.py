import unittest
from unittest.mock import patch
from triage import main, missing


class Triage(unittest.TestCase):
    @patch("subprocess.check_output", return_value=b'[[{"number":7,"state":"open","labels":[],"title":"fix: test"}]]')
    @patch("subprocess.run")
    def test_event_writes(self, write, read):
        for event, dry, expected in [
            ("issues", "", True), ("pull_request_target", "", True), ("schedule", "", True),
            ("workflow_dispatch", "true", False), ("workflow_dispatch", "false", True),
            ("workflow_dispatch", "", False), ("", "", False),
        ]:
            env = {"GITHUB_REPOSITORY": "example/test", "GITHUB_EVENT_NAME": event, "DRY_RUN": dry}
            with self.subTest(event=event, dry=dry), patch.dict("os.environ", env, clear=True):
                write.reset_mock()
                main()
                self.assertEqual(write.called, expected)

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
