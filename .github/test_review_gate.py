import json
import unittest

from review_gate import verdict


class ReviewGate(unittest.TestCase):
    def test_current_clean_app_receipt_only(self):
        def receipt(user=199175422, **changes):
            review = dict(commit_sha="head", status="completed", has_any_findings=False,
                          has_unresolved_findings=False)
            data = json.dumps({"code_review": {**review, **changes}})
            return {"user": {"id": user}, "body": f"<!-- codex-review-state:v1 {data} -->"}

        self.assertEqual(verdict([receipt()], "head")[0], "success")
        for comments in ([], [receipt(1)], [dict(receipt(), body="<!-- codex-review-state:v1 { -->")], [receipt(commit_sha="old")],
                         [receipt(), receipt(status="running")]):
            self.assertEqual(verdict(comments, "head")[0], "pending")
        for changes in (dict(has_any_findings=True), dict(has_unresolved_findings=True),
                        dict(has_any_findings=None)):
            self.assertEqual(verdict([receipt(**changes)], "head")[0], "failure")
