"""[INPUT]: Public AAO reasoning observations and public topic or evidence indicators.
[OUTPUT]: Review candidates with shared tags and differing attributed findings.
[POS]: Retrieval aid for AAO calibration, without a finding of inconsistency.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from itertools import combinations
from pathlib import Path
from typing import Any


FINDINGS = ("substantial_merit", "national_importance", "well_positioned", "balancing")
STATUSES = {"established", "not_established", "reserved"}
INDICATORS = {
    "business_plan", "economic_impact", "expert_opinion", "job_creation", "patent",
    "publication", "recommendation_letter",
}


class ComparisonError(ValueError):
    """The public comparison inputs do not meet the bounded schema."""


def load_json(path: Path) -> Any:
    if path.is_symlink():
        raise ComparisonError(f"Symlink input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_reasoning(rows: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(rows, list):
        raise ComparisonError("Reasoning observations must be a list")
    observations: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
                "document", "sha256", "method", "findings", "ambiguous", "indicators"}:
            raise ComparisonError("Unexpected reasoning fields")
        document = row["document"]
        if not isinstance(document, str) or not re.fullmatch(r"[A-Z]{3}[0-9]{6}_[0-9]{2}B5203\.pdf", document) or document in observations:
            raise ComparisonError("Invalid or duplicate document")
        if (row["method"] not in {"dhanasar_reasoning_v1", "dhanasar_reasoning_v3"}
                or not isinstance(row["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", row["sha256"])):
            raise ComparisonError("Invalid reason provenance")
        if not isinstance(row["findings"], dict) or set(row["findings"]) != set(FINDINGS):
            raise ComparisonError("Unexpected findings")
        for name, finding in row["findings"].items():
            if finding is None:
                continue
            if (not isinstance(finding, dict) or set(finding) != {"status", "page", "attribution"}
                    or finding["status"] not in STATUSES
                    or type(finding["page"]) is not int or finding["page"] < 1
                    or finding["attribution"] != "current_aao"):
                raise ComparisonError(f"Invalid finding for {document}: {name}")
        if not isinstance(row["ambiguous"], list):
            raise ComparisonError("Ambiguous findings must be a list")
        for note in row["ambiguous"]:
            if (not isinstance(note, dict) or set(note) != {"prong", "page", "reason"}
                    or note["prong"] not in FINDINGS
                    or type(note["page"]) is not int or note["page"] < 1
                    or note["reason"] not in {"reported_prior_finding", "unattributed", "conflicting_phrases"}):
                raise ComparisonError("Invalid ambiguous finding")
        if not isinstance(row["indicators"], list):
            raise ComparisonError("Indicators must be a list")
        indicator_names = set()
        for indicator in row["indicators"]:
            if (not isinstance(indicator, dict) or set(indicator) != {"name", "page", "attribution"}
                    or indicator["name"] not in INDICATORS
                    or type(indicator["page"]) is not int or indicator["page"] < 1
                    or indicator["attribution"] != "document_mention"
                    or indicator["name"] in indicator_names):
                raise ComparisonError(f"Invalid indicator for {document}")
            indicator_names.add(indicator["name"])
        observations[document] = row
    return observations


def validate_tags(tags: Any, documents: set[str]) -> dict[str, frozenset[str]]:
    if not isinstance(tags, dict) or set(tags) - documents:
        raise ComparisonError("Tags include an unknown document")
    result: dict[str, frozenset[str]] = {}
    for document, values in tags.items():
        if (not isinstance(values, list) or len(values) != len(set(values))
                or any(not isinstance(value, str) or not value.isascii() or not value.islower()
                       or not value.replace("_", "").isalpha() for value in values)):
            raise ComparisonError(f"Invalid tags for {document}")
        result[document] = frozenset(values)
    return result


def current_findings(row: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {name: finding for name, finding in row["findings"].items()
            if finding is not None and finding["status"] in {"established", "not_established"}}


def indicator_pages(row: dict[str, Any]) -> dict[str, int]:
    return {indicator["name"]: indicator["page"] for indicator in row["indicators"]}


def candidates(rows: list[dict[str, Any]], tags: dict[str, list[str]] | None = None,
               minimum_shared: int = 2, mode: str = "reviewer_tags") -> list[dict[str, Any]]:
    if type(minimum_shared) is not int or minimum_shared < 1:
        raise ComparisonError("minimum_shared must be a positive integer")
    observations = validate_reasoning(rows)
    if mode not in {"reviewer_tags", "indicators"}:
        raise ComparisonError("Unknown comparison mode")
    tag_sets = validate_tags(tags or {}, set(observations)) if mode == "reviewer_tags" else {}
    result = []
    for left_name, right_name in combinations(sorted(observations), 2):
        if mode == "reviewer_tags":
            shared = sorted(tag_sets.get(left_name, frozenset()) & tag_sets.get(right_name, frozenset()))
            left_indicator_pages = right_indicator_pages = {}
        else:
            left_indicator_pages = indicator_pages(observations[left_name])
            right_indicator_pages = indicator_pages(observations[right_name])
            shared = sorted(set(left_indicator_pages) & set(right_indicator_pages))
        if len(shared) < minimum_shared:
            continue
        left = current_findings(observations[left_name])
        right = current_findings(observations[right_name])
        different = sorted(name for name in set(left) & set(right)
                           if left[name]["status"] != right[name]["status"])
        if not different:
            continue
        result.append({
            "left": left_name,
            "right": right_name,
            "mode": mode,
            "shared_tags": shared,
            "different_findings": different,
            "left_pages": {name: left[name]["page"] for name in different},
            "right_pages": {name: right[name]["page"] for name in different},
            "left_indicator_pages": ({name: left_indicator_pages[name] for name in shared}
                                     if mode == "indicators" else {}),
            "right_indicator_pages": ({name: right_indicator_pages[name] for name in shared}
                                      if mode == "indicators" else {}),
        })
    return result


def write_csv(path: Path, pairs: list[dict[str, Any]]) -> None:
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["left", "right", "mode", "shared_tags", "different_findings", "left_pages", "right_pages",
                         "left_indicator_pages", "right_indicator_pages"])
        for pair in pairs:
            writer.writerow([pair["left"], pair["right"], pair["mode"], " ".join(pair["shared_tags"]),
                             " ".join(pair["different_findings"]), json.dumps(pair["left_pages"], sort_keys=True),
                             json.dumps(pair["right_pages"], sort_keys=True),
                             json.dumps(pair["left_indicator_pages"], sort_keys=True),
                             json.dumps(pair["right_indicator_pages"], sort_keys=True)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reasoning", type=Path)
    parser.add_argument("tags", type=Path, nargs="?")
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--minimum-shared", type=int, default=2)
    parser.add_argument("--mode", choices=("reviewer_tags", "indicators"), default="reviewer_tags")
    args = parser.parse_args()
    if args.mode == "reviewer_tags" and args.tags is None:
        parser.error("tags are required for reviewer_tags mode")
    pairs = candidates(load_json(args.reasoning), load_json(args.tags) if args.tags else None,
                       args.minimum_shared, args.mode)
    write_csv(args.csv, pairs)
    print("review_candidates", len(pairs))
