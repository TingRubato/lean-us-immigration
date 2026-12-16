"""[INPUT]: Local Git remote, synthetic receipts and deterministic clock.
[OUTPUT]: Publication, freshness and provenance regression checks.
[POS]: Tests of the monitored data boundary.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
import monitor
import relay


class ReceiptTests(unittest.TestCase):
    def test_push_signal_and_payload_allowlist(self):
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", remote], check=True)
        signal = ".github/workflows/spark.yml"
        with patch.object(relay, "REMOTE", str(remote)), patch.dict("os.environ", NIW_DEPLOY_KEY="unused"):
            for branch, files in [(relay.BRANCH, ["receipt.json", "one.bin"]),
                                  ("observations/aao", ["niw.json", "heartbeat.json", "incremental.json"])]:
                folder = self.root / branch
                folder.mkdir(parents=True)
                for name in files + ["unrelated.txt"]:
                    (folder / name).write_text("[]")
                relay.publish(folder, branch)
                names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", branch],
                                                cwd=remote, text=True).splitlines()
                self.assertCountEqual(names, [*files, signal])
                self.assertEqual(subprocess.check_output(["git", "show", f"{branch}:{signal}"], cwd=remote),
                                 (monitor.ROOT / signal).read_bytes())

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.now = dt.datetime(2026, 12, 13, tzinfo=dt.timezone.utc)
        self.source = dict(source_id="chapter", canonical_url="https://www.uscis.gov/test",
                           identity_terms=["Chapter 5"], format="html")
        raw = b"<html>Chapter 5</html>"
        (self.root / "chapter.bin").write_bytes(raw)
        self.entry = dict(transformation=monitor.HTML_VERSION, response_sha256=hashlib.sha256(raw).hexdigest(), url=self.source["canonical_url"], sha256=hashlib.sha256(raw).hexdigest(),
                          retrieved_at="2026-12-12T23:00:00Z", content_type="text/html")

    def read(self, **changes):
        (self.root / "receipt.json").write_text(json.dumps({"chapter": self.entry | changes}))
        return monitor.observed(self.source, self.root, self.now)

    def test_registered_acquisition_boundaries(self):
        sources = monitor.load_manifest()
        hosts = {monitor.urllib.parse.urlsplit(source["canonical_url"]).hostname
                 for source in sources if monitor.uses_relay(source)}
        self.assertEqual(hosts, {"www.uscis.gov", "www.justice.gov"})

    def test_archive_preserves_links_and_text(self):
        raw = (b'<html><!--private--><script type="application/json">config</script>'
               b'<p class="js-view-dom-id-x" onclick="config" data-token="config">'
               b'<a href="#fn1">Chapter 5 &amp; notes</a></p></html>')
        clean = monitor.archive_bytes(self.source, raw)
        self.assertEqual(clean, b'<html><p><a href="#fn1">Chapter 5 &amp; notes</a></p></html>')
        self.assertEqual(clean, monitor.archive_bytes(self.source, clean))

    def test_unsafe_receipt_even_with_matching_hash(self):
        raw = b"<html>Chapter 5<script>config</script></html>"
        (self.root / "chapter.bin").write_bytes(raw)
        with self.assertRaisesRegex(monitor.SourceError, "Unsafe"):
            self.read(sha256=hashlib.sha256(raw).hexdigest())

    def test_reject_missing_provenance(self):
        with self.assertRaisesRegex(monitor.SourceError, "provenance"):
            self.read(response_sha256=None)

    def test_residual_key_and_broken_script_fail_closed(self):
        for raw in (b"AIza" + b"x"*35, b"<script>unfinished"):
            with self.assertRaises(monitor.SourceError):
                monitor.archive_bytes(self.source, raw)

    def test_preserve_capture_time(self):
        self.assertEqual(self.read()[2], self.entry["retrieved_at"])

    def test_stale_or_future(self):
        for value in ("2026-12-12T00:00:00Z", "2026-12-13T00:00:01Z"):
            with self.assertRaisesRegex(monitor.SourceError, "stale or future"):
                self.read(retrieved_at=value)

    def test_wrong_source_or_hash(self):
        for change in (dict(url="https://example.org/"), dict(sha256="0"*64)):
            with self.assertRaisesRegex(monitor.SourceError, "mismatch"):
                self.read(**change)

    def test_missing_file(self):
        (self.root / "chapter.bin").unlink()
        with self.assertRaises(monitor.SourceError):
            self.read()
