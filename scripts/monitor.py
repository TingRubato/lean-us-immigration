#!/usr/bin/env python3
"""[INPUT]: Registered URLs, original responses and relay receipts.
[OUTPUT]: Filtered HTML, provenance checks and pending source comparisons.
[POS]: Acquisition and archival layer for diff.py.
[PROTOCOL]: Update this header on change, then check AGENTS.md

The tool treats transport or content-validation failures as failures.  A failed
fetch never deletes a snapshot and therefore cannot be classified as a legal
or policy deletion.  Machine-detected changes are always review candidates.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from diff import classify_diff, markdown_diff, normalized_lines

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "corpus" / "manifest.json"
SNAPSHOTS = ROOT / "data" / "snapshots"
CHANGES = ROOT / "data" / "changes"
REPORTS = ROOT / "reports" / "policy-changes"
USER_AGENT = "lean-us-immigration-source-monitor/0.1 (+https://github.com/TingRubato/lean-us-immigration)"
REQUIRED_FIELDS = frozenset({"source_id", "title", "authority_type", "canonical_url", "identity_terms", "published_at", "effective_from", "effective_until", "format", "jurisdiction", "supersedes", "review_status"})
SENSITIVE_PATTERNS = (
    re.compile(rb"\b\d{3}-\d{2}-\d{4}\b"),  # U.S. Social Security-number form
    re.compile(rb"\b[A-Z]{1,2}\d{7,9}\b"),  # common immigration identifier forms
)


class SourceError(RuntimeError):
    """An official source could not be acquired or validated safely."""


@dataclasses.dataclass(frozen=True)
class Snapshot:
    source_id: str
    retrieved_at: str
    sha256: str
    content_path: str
    content_type: str
    byte_count: int
    canonical_url: str
    response_sha256: str | None = None
    transformation: str | None = None


HTML_VERSION = "legal-html-v1"
KEY = re.compile(rb"AIza[0-9A-Za-z_-]{35}")


class LegalHTML(HTMLParser):
    """Keep text, document structure, anchors and table semantics."""
    excluded = {"script", "style", "noscript", "iframe"}
    omitted = {"meta", "link", "input", "embed", "param", "source"}
    attributes = {"id", "href", "name", "alt", "title", "lang", "dir",
                  "rowspan", "colspan", "scope", "headers", "start", "type",
                  "reversed", "datetime", "cite", "abbr", "aria-label"}

    def __init__(self):
        super().__init__()
        self.skip = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.excluded:
            self.skip.append(tag)
        elif not self.skip and tag not in self.omitted:
            self.parts.append("<" + tag)
            for key, value in attrs:
                if key == "class" and "pm-resource__update_header" in (value or "").split():
                    self.parts.append(' class="pm-resource__update_header"')
                if key in self.attributes or (tag == "li" and key == "value"):
                    self.parts.append(f' {key}="{escape(value or "")}"')
            self.parts.append(">")

    def handle_endtag(self, tag):
        if tag in self.excluded:
            if not self.skip or self.skip.pop() != tag:
                raise SourceError("Unbalanced excluded markup")
        elif not self.skip and tag not in self.omitted:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(escape(data, quote=False))


def archive_bytes(source, raw):
    payload = raw
    if source["format"] == "html":
        parser = LegalHTML()
        parser.feed(raw.decode("utf-8-sig"))
        parser.close()
        if parser.skip:
            raise SourceError("Incomplete excluded markup")
        payload = "".join(parser.parts).encode()
        if normalized_lines(raw) != normalized_lines(payload):
            raise SourceError("HTML transformation altered text or links")
    if KEY.search(payload) or any(pattern.search(payload) for pattern in SENSITIVE_PATTERNS):
        raise SourceError("Potential credential or personal identifier")
    return payload


def check_archive(source, payload, response_hash, version):
    if source["format"] == "html":
        if version != HTML_VERSION or not re.fullmatch("[a-f0-9]{64}", response_hash or ""):
            raise SourceError("Missing HTML provenance")
    if archive_bytes(source, payload) != payload:
        raise SourceError("Unsafe archive representation")
    validate_identity(source, payload)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_manifest(path: Path = MANIFEST) -> list[dict[str, Any]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema_version") != 1 or not isinstance(document.get("sources"), list):
        raise SourceError("manifest must use schema_version 1 and contain a sources list")
    if not document["sources"]:
        raise SourceError("Empty source register")
    seen: set[str] = set()
    for source in document["sources"]:
        missing = REQUIRED_FIELDS.difference(source)
        if missing:
            raise SourceError(f"source is missing fields: {', '.join(sorted(missing))}")
        source_id = source["source_id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", source_id) or source_id in seen:
            raise SourceError(f"invalid or duplicate source_id: {source_id!r}")
        if not source["canonical_url"].startswith("https://"):
            raise SourceError(f"source {source_id} must use an HTTPS canonical_url")
        if urllib.parse.urlsplit(source["canonical_url"]).hostname not in {
            "www.uscis.gov", "www.govinfo.gov", "uscode.house.gov", "www.justice.gov", "www.ecfr.gov"
        } or not source["identity_terms"]:
            raise SourceError("Unrecognized source or empty identity terms")
        seen.add(source_id)
    return document["sources"]


def fetch(source: dict[str, Any], opener: Callable[..., Any] = urllib.request.urlopen) -> tuple[bytes, str]:
    url = source["canonical_url"]
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xml,application/pdf;q=0.9,*/*;q=0.1"})
    try:
        with opener(request, timeout=30) as response:
            status = getattr(response, "status", 200)
            payload = response.read()
            content_type = response.headers.get_content_type() if response.headers else "application/octet-stream"
            final_url = response.geturl() if hasattr(response, "geturl") else url
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceError(f"fetch failed for {url}: {exc}") from exc
    if status < 200 or status >= 300:
        raise SourceError(f"fetch failed for {url}: HTTP {status}")
    if len(payload.strip()) < 128:
        raise SourceError(f"fetch failed for {url}: response is unexpectedly small")
    if re.search(rb"<(?:html|body)[^>]*>\s*</(?:body|html)>", payload[:4096], re.I):
        raise SourceError(f"fetch failed for {url}: response appears empty")
    if urllib.parse.urlparse(final_url).hostname != urllib.parse.urlparse(url).hostname:
        raise SourceError(f"fetch failed for {url}: redirected to unrecognized host {final_url}")
    if final_url != url:
        raise SourceError(f"Unreviewed redirect: {final_url}")
    validate_identity(source, payload)
    return payload, content_type


def validate_identity(source, payload):
    if source["format"] == "pdf":
        if not payload.startswith(b"%PDF-") or b"%%EOF" not in payload[-2048:]:
            raise SourceError("Invalid PDF")
        try:
            text = subprocess.run(["pdftotext", "-", "-"], input=payload, timeout=15,
                                  capture_output=True, check=True).stdout.decode()
        except (OSError, subprocess.SubprocessError) as exc:
            raise SourceError("Cannot extract PDF with Poppler") from exc
    else:
        text = payload.decode("utf-8-sig")
        closing = "</html>" if source["format"] == "html" else "</cfrgranule>"
        if closing not in text.lower():
            raise SourceError(f"Incomplete document for {source['source_id']}")
    missing = [term for term in source["identity_terms"] if term.casefold() not in text.casefold()]
    if missing:
        raise SourceError(f"{source['source_id']}: identity mismatch {missing}")


def snapshot_dir(source_id: str) -> Path:
    return SNAPSHOTS / source_id


def metadata_files(source_id: str) -> list[Path]:
    return sorted(snapshot_dir(source_id).glob("*.json"))


def latest_snapshot(source_id: str) -> Snapshot | None:
    files = metadata_files(source_id)
    if not files:
        return None
    return Snapshot(**json.loads(files[-1].read_text(encoding="utf-8")))


def snapshots(source_id: str) -> list[Snapshot]:
    return [Snapshot(**json.loads(path.read_text(encoding="utf-8"))) for path in metadata_files(source_id)]


def store_snapshot(source: dict[str, Any], content: bytes, content_type: str, retrieved_at: str | None = None, response_hash=None) -> tuple[Snapshot, Snapshot | None, dict[str, int] | None]:
    version = None
    if source["format"] == "html":
        version = HTML_VERSION
        response_hash = response_hash or hashlib.sha256(content).hexdigest()
    content = archive_bytes(source, content)
    check_archive(source, content, response_hash, version)
    retrieved_at = retrieved_at or utc_now()
    digest = hashlib.sha256(content).hexdigest()
    directory = snapshot_dir(source["source_id"])
    directory.mkdir(parents=True, exist_ok=True)
    previous = latest_snapshot(source["source_id"])
    if previous and previous.sha256 == digest:
        return previous, previous, None
    if previous and retrieved_at <= previous.retrieved_at:
        raise SourceError("Refusing an out-of-order or colliding snapshot")
    stamp = retrieved_at.replace(":", "-")
    content_path = directory / f"{stamp}.bin"
    content_path.write_bytes(content)
    snapshot = Snapshot(source["source_id"], retrieved_at, digest, str(content_path.relative_to(ROOT)), content_type, len(content), source["canonical_url"], response_hash, version)
    (directory / f"{stamp}.json").write_text(json.dumps(dataclasses.asdict(snapshot), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    changes = None
    if previous:
        prior_content = (ROOT / previous.content_path).read_bytes()
        changes = classify_diff(prior_content, content)
        CHANGES.mkdir(parents=True, exist_ok=True)
        (CHANGES / f"{source['source_id']}-{stamp}.json").write_text(json.dumps({"source_id": source["source_id"], "previous_sha256": previous.sha256, "current_sha256": digest, "status": "pending_human_review", **changes}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        write_report(source, previous, snapshot, changes, markdown_diff(prior_content, content))
    return snapshot, previous, changes


def write_report(source: dict[str, Any], previous: Snapshot, current: Snapshot, changes: dict[str, int], text_diff: str) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    report = REPORTS / f"{source['source_id']}-{current.retrieved_at.replace(':', '-')}.md"
    report.write_text(
        "# Source change pending human review\n\n"
        f"- Source: [{source['title']}]({source['canonical_url']})\n"
        f"- Authority type: `{source['authority_type']}`\n"
        f"- Previous SHA-256: `{previous.sha256}`\n"
        f"- Current SHA-256: `{current.sha256}`\n"
        f"- Retrieved: `{current.retrieved_at}`\n"
        f"- Classification: {json.dumps(changes, sort_keys=True)}\n\n"
        "This is a machine-detected content change. It does not establish an effective legal or policy rule. Review source text, publication and effective dates, authority, and legal significance before changing a formal model.\n"
        f"\n## Text diff\n\n{text_diff}\n",
        encoding="utf-8",
    )


def verify_snapshot_integrity(source: dict[str, Any]) -> None:
    records = snapshots(source["source_id"])
    if not records:
        raise SourceError(f"{source['source_id']}: no baseline snapshot")
    for record in records:
        content_path = ROOT / record.content_path
        if not content_path.is_file():
            raise SourceError(f"{source['source_id']}: missing snapshot content {record.content_path}")
        payload = content_path.read_bytes()
        if record.source_id != source["source_id"] or record.canonical_url != source["canonical_url"]:
            raise SourceError("Snapshot identity mismatch")
        if record.byte_count != len(payload):
            raise SourceError("Snapshot length mismatch")
        actual = hashlib.sha256(payload).hexdigest()
        if actual != record.sha256:
            raise SourceError(f"{source['source_id']}: snapshot hash mismatch for {record.content_path}")


        check_archive(source, payload, record.response_sha256, record.transformation)


def uses_relay(source):
    return urllib.parse.urlsplit(source["canonical_url"]).hostname in {"www.uscis.gov", "www.justice.gov"}


def observed(source, directory, now):
    key = source["source_id"]
    try:
        record = json.loads((directory / "receipt.json").read_text())[key]
        stamp = record["retrieved_at"]
        age = now - dt.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        path = directory / f"{key}.bin"
        if path.is_symlink() or not path.is_file():
            raise SourceError(f"{key}: missing regular file")
        payload = path.read_bytes()
        if not dt.timedelta(0) <= age < dt.timedelta(hours=24):
            raise SourceError(f"{key}: stale or future receipt {stamp}")
        if record["url"] != source["canonical_url"] or hashlib.sha256(payload).hexdigest() != record["sha256"]:
            raise SourceError(f"{key}: receipt mismatch")
        check_archive(source, payload, record.get("response_sha256"), record.get("transformation"))
        return payload, record["content_type"], stamp, record.get("response_sha256")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SourceError(f"{key}: invalid observation: {exc}") from exc


def run(check_only: bool = False, delay_seconds: float = 1.0, relay=None) -> int:
    sources = load_manifest()
    failures: list[str] = []
    for index, source in enumerate(sources):
        try:
            if check_only:
                verify_snapshot_integrity(source)
                print(f"VALID {source['source_id']}")
            else:
                stamp = response_hash = None
                if relay and uses_relay(source):
                    content, content_type, stamp, response_hash = observed(source, relay, dt.datetime.now(dt.timezone.utc))
                    print(f"Agency receipt {stamp}")
                else:
                    content, content_type = fetch(source)
                current, previous, diff = store_snapshot(source, content, content_type, stamp, response_hash)
                print(f"{'CHANGED' if diff else 'UNCHANGED'} {source['source_id']} {current.sha256}")
        except (SourceError, UnicodeError) as exc:
            failures.append(str(exc))
        if not check_only and index + 1 < len(sources): time.sleep(delay_seconds)
    for failure in failures: print(f"ERROR {failure}", file=sys.stderr)
    if failures: return 2
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate local snapshot hashes without network access")
    parser.add_argument("--relay", type=Path, help="verified Agency receipt directory")
    arguments = parser.parse_args()
    raise SystemExit(run(check_only=arguments.check, relay=arguments.relay))
