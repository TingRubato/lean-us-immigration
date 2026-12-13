"""[INPUT]: Synthetic text and binary examples.
[OUTPUT]: Regression tests for comparison boundaries.
[POS]: Offline checks for diff.py.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from diff import classify_diff, markdown_diff


class DiffTests(unittest.TestCase):
    def test_formatting(self):
        change = classify_diff(b"<p>one two</p>", b'<p class="x">one  <b>two</b></p>')
        self.assertEqual(change["kind"], "markup_or_metadata")

    def test_review_hints(self):
        old = b"(a) May grant"
        new = b"(b) Evidence required under 8 CFR effective today"
        self.assertEqual(len(classify_diff(old, new)["hints"]), 6)
        self.assertIn("-(a) May grant", markdown_diff(old, new))

    def test_add_delete(self):
        change = classify_diff(b"A\nB\nC", b"B\nC\nD")
        self.assertEqual((change["added_blocks"], change["deleted_blocks"]), (1, 1))

    def test_binary(self):
        self.assertEqual(classify_diff(b"%PDF-1", b"%PDF-2")["kind"], "binary_review")
