#!/usr/bin/env python3
"""[INPUT]: eCFR Versioner API and previous XML records in data/ecfr.
[OUTPUT]: Dated snapshots, pending comparisons or an explicit history-only warning.
[POS]: Dynamic regulation tracker for 8 CFR 204.5 and 8 CFR 204.12.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import gzip
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as etree
from pathlib import Path
from typing import Any, Callable

from diff import classify_diff, markdown_diff

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data" / "ecfr"
API = "https://www.ecfr.gov/api/versioner/v1"
TITLE = 8
SECTIONS = ("204.5", "204.12")
REQUIRED_TEXT = {
    "204.5": "Petitions for employment-based immigrants.",
    "204.12": "medically underserved area or VA facility",
}
USER_AGENT = "lean-us-immigration-ecfr-monitor/0.2 (+https://github.com/TingRubato/lean-us-immigration)"
RETRY_DELAYS = (1, 2)
RETRY_ATTEMPTS = len(RETRY_DELAYS) + 1
TRANSIENT_HTTP_STATUS = frozenset({429, 500, 502, 503, 504})
REQUEST_TIMEOUT_SECONDS = 15


class EcfrError(RuntimeError):
    """The official versioner service did not supply a usable document."""


class EcfrTransientError(EcfrError):
    """A retryable official service failure exhausted its bounded attempts."""


@dataclasses.dataclass(frozen=True)
class Record:
    section: str
    retrieved_at: str
    up_to_date_as_of: str
    latest_issue_date: str
    sha256: str
    byte_count: int
    content_path: str
    api_url: str
    version_history: list[dict[str, Any]]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def request_bytes(
        url: str, headers: dict[str, str], kind: str,
        opener: Callable[..., Any] = urllib.request.urlopen,
        sleeper: Callable[[float], None] = time.sleep,
) -> tuple[int, str, Any, bytes]:
    request = urllib.request.Request(url, headers=headers)
    for attempt in range(RETRY_ATTEMPTS):
        try:
            with opener(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return getattr(response, "status", 200), response.geturl(), response.headers, response.read()
        except OSError as error:
            if isinstance(error, urllib.error.HTTPError) and error.code not in TRANSIENT_HTTP_STATUS:
                raise EcfrError(f"eCFR {kind} fetch failed for {url}: {error}") from error
            if attempt == RETRY_ATTEMPTS - 1:
                raise EcfrTransientError(f"eCFR {kind} fetch failed for {url}: {error}") from error
            print(f"RETRY eCFR {kind} {attempt + 1}/{len(RETRY_DELAYS)} for {url}: {error}", file=sys.stderr)
            sleeper(RETRY_DELAYS[attempt])
    raise AssertionError("unreachable")


def request_json(
        url: str, opener: Callable[..., Any] = urllib.request.urlopen,
        sleeper: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    status, final_url, _headers, data = request_bytes(
        url, {"User-Agent": USER_AGENT, "Accept": "application/json"}, "API", opener, sleeper)
    if status != 200 or final_url != url:
        raise EcfrError(f"eCFR API returned unsafe response for {url}: HTTP {status}, {final_url}")
    try:
        return json.loads(data)
    except json.JSONDecodeError as exc:
        raise EcfrError(f"eCFR API returned invalid JSON for {url}") from exc


def request_xml(
        url: str, opener: Callable[..., Any] = urllib.request.urlopen,
        sleeper: Callable[[float], None] = time.sleep,
) -> bytes:
    status, final_url, headers, data = request_bytes(
        url,
        {"User-Agent": USER_AGENT, "Accept": "application/xml", "Accept-Encoding": "gzip"},
        "XML", opener, sleeper,
    )
    if status != 200 or final_url != url:
        raise EcfrError(f"eCFR XML returned unsafe response for {url}: HTTP {status}, {final_url}")
    if headers.get("Content-Encoding") == "gzip":
        data = gzip.decompress(data)
    if not data.startswith(b"<?xml") or len(data) < 1024:
        raise EcfrError(f"eCFR XML response is incomplete for {url}")
    return data


def title_status() -> dict[str, Any]:
    document = request_json(f"{API}/titles.json")
    if document.get("meta", {}).get("import_in_progress") is not False:
        raise EcfrError("eCFR reports an import in progress; refusing an unstable snapshot")
    matches = [entry for entry in document.get("titles", []) if entry.get("number") == TITLE]
    if len(matches) != 1:
        raise EcfrError("eCFR title 8 status is missing or ambiguous")
    status = matches[0]
    if not status.get("up_to_date_as_of") or not status.get("latest_issue_date"):
        raise EcfrError("eCFR title 8 does not identify its issue date")
    return status


def section_history() -> dict[str, list[dict[str, Any]]]:
    entries: list[dict[str, Any]] = []
    for page in range(1, 20):
        document = request_json(f"{API}/versions/title-8.json?page={page}")
        entries.extend(document.get("content_versions", []))
        if page >= int(document.get("meta", {}).get("total_pages", 0)):
            break
    else:
        raise EcfrError("eCFR version history pagination exceeded safety limit")
    histories = {section: [] for section in SECTIONS}
    for entry in entries:
        if entry.get("identifier") in histories and entry.get("type") == "section":
            histories[entry["identifier"]].append(entry)
    for section, history in histories.items():
        if not history:
            raise EcfrError(f"eCFR history contains no records for 8 CFR {section}")
        history.sort(key=lambda item: (item["issue_date"], item["date"]))
    return histories


def serialize_section(element: etree.Element) -> bytes:
    return etree.tostring(element, encoding="utf-8", xml_declaration=True)


def validate_section_element(element: etree.Element, section: str) -> None:
    if (element.tag != "DIV8" or element.get("N") != section or
            REQUIRED_TEXT[section] not in element.findtext("HEAD", "") or not element.findall("P")):
        raise EcfrError(f"Missing, duplicate or incomplete section {section}")


def extract_section(section_xml: bytes, section: str) -> bytes:
    try:
        element = etree.fromstring(section_xml)
    except etree.ParseError as exc:
        raise EcfrError(f"eCFR section {section} XML is not parseable") from exc
    validate_section_element(element, section)
    return serialize_section(element)


def extract_sections(part_xml: bytes) -> dict[str, bytes]:
    try:
        root = etree.fromstring(part_xml)
    except etree.ParseError as exc:
        raise EcfrError("eCFR part XML is not parseable") from exc
    if root.tag != "DIV5" or root.get("N") != "204":
        raise EcfrError("Incorrect eCFR part")
    for section in SECTIONS:
        matches = [item for item in root.iter("DIV8") if item.get("N") == section]
        if len(matches) != 1:
            raise EcfrError(f"Missing, duplicate or incomplete section {section}")
        validate_section_element(matches[0], section)
    extracted = {element.get("N"): serialize_section(element)
                 for element in root.iter("DIV8") if element.get("N") in SECTIONS}
    missing = set(SECTIONS) - extracted.keys()
    if missing:
        raise EcfrError(f"eCFR part XML omitted required sections: {sorted(missing)}")
    return extracted


def fetch_sections(currency_date: str) -> dict[str, tuple[bytes, str]]:
    part_url = f"{API}/full/{currency_date}/title-8.xml?part=204"
    try:
        part_sections = extract_sections(request_xml(part_url))
    except EcfrTransientError as part_error:
        print(f"FALLBACK eCFR section XML after part fetch failure: {part_url}", file=sys.stderr)
        sections: dict[str, tuple[bytes, str]] = {}
        for section in SECTIONS:
            section_url = f"{part_url}&section={section}"
            try:
                sections[section] = (extract_section(request_xml(section_url), section), section_url)
            except EcfrError as section_error:
                raise type(section_error)(
                    f"eCFR part XML unavailable ({part_error}); section fallback failed for {section}: {section_error}"
                ) from section_error
        return sections
    return {section: (payload, part_url) for section, payload in part_sections.items()}


def metadata(section: str) -> list[Path]:
    return sorted((STORE / section).glob("*.json"))


def latest(section: str) -> Record | None:
    paths = metadata(section)
    return Record(**json.loads(paths[-1].read_text())) if paths else None


def validate_record(record: Record) -> None:
    content = ROOT / record.content_path
    if not content.is_file() or content.stat().st_size != record.byte_count:
        raise EcfrError(f"8 CFR {record.section}: stored content is missing or truncated")
    payload = content.read_bytes()
    if hashlib.sha256(payload).hexdigest() != record.sha256:
        raise EcfrError(f"8 CFR {record.section}: stored content hash mismatch")
    if f'N="{record.section}"'.encode() not in payload:
        raise EcfrError(f"8 CFR {record.section}: stored content identity mismatch")
    if REQUIRED_TEXT[record.section].encode() not in payload:
        raise EcfrError(f"8 CFR {record.section}: stored content lacks required heading text")
    element = etree.fromstring(payload)
    if element.tag != "DIV8" or element.get("N") != record.section:
        raise EcfrError("Invalid XML section root")


def store(section: str, payload: bytes, status: dict[str, Any], history: list[dict[str, Any]], api_url: str, retrieved_at: str | None = None) -> tuple[Record, Record | None, dict[str, Any] | None]:
    retrieved_at = retrieved_at or utc_now()
    digest = hashlib.sha256(payload).hexdigest()
    previous = latest(section)
    if previous and previous.version_history == history:
        prior = (ROOT / previous.content_path).read_bytes()
        if previous.sha256 == digest or prior.rstrip() == payload.rstrip():
            return previous, previous, None
    if previous and (previous.retrieved_at >= retrieved_at or
                     previous.up_to_date_as_of > status["up_to_date_as_of"]):
        raise EcfrError("Stale eCFR data or colliding retrieval time")
    directory = STORE / section
    directory.mkdir(parents=True, exist_ok=True)
    stamp = retrieved_at.replace(":", "-")
    content = directory / f"{stamp}.xml"
    content.write_bytes(payload)
    record = Record(section, retrieved_at, status["up_to_date_as_of"], status["latest_issue_date"], digest, len(payload), str(content.relative_to(ROOT)), api_url, history)
    (directory / f"{stamp}.json").write_text(json.dumps(dataclasses.asdict(record), indent=2, sort_keys=True) + "\n")
    change = None
    if previous:
        prior = (ROOT / previous.content_path).read_bytes()
        change = {**classify_diff(prior, payload), "status": "pending_human_review"}
        if previous.version_history != history:
            change["hints"].append("version_history")
        report = STORE / "reports"
        report.mkdir(parents=True, exist_ok=True)
        (report / f"{section}-{stamp}.md").write_text(
            f"# 8 CFR {section} change pending human review\n\n"
            f"- Previous SHA-256: `{previous.sha256}`\n"
            f"- Current SHA-256: `{record.sha256}`\n"
            f"- Current eCFR issue date: `{record.latest_issue_date}`\n"
            f"- Current eCFR currency date: `{record.up_to_date_as_of}`\n"
            f"- Machine classification: `{json.dumps(change, sort_keys=True)}`\n\n"
            "Review the XML, Federal Register history, applicability and effective date before altering a legal model.\n\n"
            f"## Text diff\n\n{markdown_diff(prior, payload)}", encoding="utf-8")
    return record, previous, change


def run(check_only: bool = False) -> int:
    if check_only:
        try:
            for section in SECTIONS:
                paths = metadata(section)
                if not paths:
                    raise EcfrError(f"8 CFR {section}: no local snapshot")
                for path in paths:
                    record = Record(**json.loads(path.read_text()))
                    if record.section != section or ROOT / record.content_path != path.with_suffix(".xml"):
                        raise EcfrError(f"Misplaced record for {section}")
                    if not record.version_history or any(
                            item["identifier"] != section for item in record.version_history):
                        raise EcfrError(f"Invalid history for {section}")
                    validate_record(record)
                    print(f"VALID 8 CFR {section} {record.sha256}")
        except EcfrError as exc:
            print(f"ERROR {exc}", file=sys.stderr)
            return 2
        return 0
    try:
        status = title_status()
        print("Title 8 current through", status["up_to_date_as_of"], "issued", status["latest_issue_date"])
        histories = section_history()
        try:
            sections = fetch_sections(status["up_to_date_as_of"])
        except EcfrTransientError as exc:
            for section in SECTIONS:
                prior = latest(section)
                if (not prior or prior.section != section or prior.version_history != histories[section]
                        or prior.up_to_date_as_of > status["up_to_date_as_of"]):
                    raise EcfrError(f"Cannot confirm unchanged history for 8 CFR {section}: {exc}") from exc
                validate_record(prior)
                print(f"HISTORY ONLY 8 CFR {section}: verified archive through {prior.up_to_date_as_of}")
            print(f"::warning::No fresh eCFR XML. Both live histories match the archive. {exc}", file=sys.stderr)
            return 0
        for section, (payload, api_url) in sections.items():
            record, _previous, change = store(section, payload, status, histories[section], api_url)
            state = "CHANGED" if change else "UNCHANGED" if _previous else "SNAPSHOT"
            print(f"{state} 8 CFR {section} {record.sha256}")
    except EcfrError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate local eCFR snapshots without network access")
    raise SystemExit(run(parser.parse_args().check))
