"""[INPUT]: Validated pending AAO records and incremental page-cited findings.
[OUTPUT]: Deterministic Markdown drafts for human legal-review of new appeals.
[POS]: Keeps generated case descriptions outside the published research corpus.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from aao import url, validate
from aao_reasons import METHOD
from check_aao import is_merits_appeal
from compare_aao import validate_reasoning


INDICATOR_LABELS = {
    "business_plan": "business plan",
    "economic_impact": "economic impact",
    "expert_opinion": "expert opinion",
    "job_creation": "job creation",
    "patent": "patent",
    "publication": "publication",
    "recommendation_letter": "recommendation letter",
}
FINDING_LABELS = {
    "substantial_merit": "substantial merit",
    "national_importance": "national importance",
    "well_positioned": "well positioned",
    "balancing": "balancing",
}
STATUS_LABELS = {
    "established": "established",
    "not_established": "not established",
    "reserved": "reserved",
}


def order_label(row: dict[str, Any]) -> str:
    values = []
    for field in ("appeal", "reopen", "reconsider"):
        if row[field] is not None:
            values.append(f"{field} {row[field]}")
    return "; ".join(values)


def pdf_link(row: dict[str, Any], page: int | None = None) -> str:
    suffix = f"#page={page}" if page is not None else ""
    return f"[{row['document']}]({url(row)}{suffix})"


def draft(row: dict[str, Any], reason: dict[str, Any]) -> list[str]:
    lines = [f"## {row['document']}", "", f"- Decision: {pdf_link(row)}",
             f"- Date: {row['decision_date']}", f"- Procedure: {row['proceeding']}",
             f"- Order: {order_label(row)}", f"- Digest: `{row['sha256']}`", "",
             "### Extracted review points", ""]
    findings = []
    for name in FINDING_LABELS:
        finding = reason["findings"][name]
        if finding is not None:
            findings.append(f"- Current AAO finding: {FINDING_LABELS[name]} — "
                            f"{STATUS_LABELS[finding['status']]} ({pdf_link(row, finding['page'])}).")
    if findings:
        lines.extend(findings)
    else:
        lines.append("- No current AAO Dhanasar finding was extracted.")
    indicators = reason["indicators"]
    if indicators:
        lines.append("- Document mentions: " + "; ".join(
            f"{INDICATOR_LABELS[item['name']]} ({pdf_link(row, item['page'])})"
            for item in sorted(indicators, key=lambda item: item["name"])
        ) + ".")
    else:
        lines.append("- No controlled evidence-topic mention was extracted.")
    if reason["ambiguous"]:
        lines.append("- Extraction notes require review: " + "; ".join(
            f"{item['prong']} on p. {item['page']} ({item['reason']})"
            for item in sorted(reason["ambiguous"], key=lambda item: (item["page"], item["prong"], item["reason"]))
        ) + ".")
    lines.extend(["", "Human review is required before any legal interpretation or publication.", ""])
    return lines


def write_drafts(rows: list[dict[str, Any]], reasons: list[dict[str, Any]], destination: Path) -> None:
    """Write review-only drafts for validated incremental observations.

    An empty incremental batch does not create or alter a draft file.
    """
    if not rows:
        if reasons:
            raise ValueError("Reasoning cannot exist without pending AAO records")
        return
    validate(rows)
    observations = validate_reasoning(reasons)
    by_document = {row["document"]: row for row in rows}
    appeals = {row["document"]: row for row in rows if is_merits_appeal(row)}
    if set(observations) != set(appeals):
        raise ValueError("Incremental reasoning must cover exactly the pending appeals")
    for document, reason in observations.items():
        if reason["method"] != METHOD or reason["sha256"] != by_document[document]["sha256"]:
            raise ValueError(f"Incremental reasoning provenance differs for {document}")
        for finding in reason["findings"].values():
            if finding is not None and finding["page"] > by_document[document]["order_page"]:
                raise ValueError(f"Finding page exceeds order page for {document}")
        for indicator in reason["indicators"]:
            if indicator["page"] > by_document[document]["order_page"]:
                raise ValueError(f"Indicator page exceeds order page for {document}")

    lines = ["# Pending AAO review drafts", "",
             "Generated from page-cited extraction. These notes are not legal conclusions.", "",
             "## New decision metadata", ""]
    for row in sorted(rows, key=lambda item: item["document"]):
        lines.append(f"- {pdf_link(row)} — {row['decision_date']}; {row['proceeding']}; {order_label(row)}.")
    for document in sorted(appeals):
        lines.extend(draft(by_document[document], observations[document]))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
