import unittest

from review_gate import checked_diff, parse


class ReviewGate(unittest.TestCase):
    def test_complete_text_only(self):
        diff = "diff --git a/x b/x\n+ok"
        self.assertEqual(checked_diff(diff, 1), diff)
        for bad in ("", diff + "\nBinary files differ", diff + "x"*120000,
                    "diff --git a/.env b/.env\n+secret", "diff --git a/a b/secrets/file.key.bak", diff + " sk-" + "x"*30):
            with self.assertRaises(ValueError):
                checked_diff(bad, 1)
        with self.assertRaises(ValueError):
            checked_diff(diff, 2)

    def test_only_explicit_clean_response_passes(self):
        def call(text, reason="stop"):
            return parse(dict(finish_reason=reason, message=dict(content=text)))
        self.assertEqual(call('{"blockers":[]}'), [])
        self.assertEqual(call('{"blockers":["bad path"]}'), ["bad path"])
        for text in ('{"blockers":false}', '{"blockers":[""]}', '{}', 'invalid'):
            with self.assertRaises((ValueError, KeyError)):
                call(text)
        with self.assertRaises(ValueError):
            call('{"blockers":[]}', "length")
