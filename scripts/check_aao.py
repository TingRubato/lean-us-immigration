"""[INPUT]: Validated AAO observations, optional scoped reasoning and the compiled NIW model.
[OUTPUT]: Calibration results, optional coverage JSON and a nonzero result for inconsistent input.
[POS]: Bridges explicit AAO findings to model witnesses without predicting case outcomes.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from aao import load_records, validate, url
from compare_aao import FINDINGS, validate_reasoning
from monitor import ROOT


class ConsistencyError(ValueError):
    """A coded finding cannot be represented by the documented calibration map."""


def outcome(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Separate findings that the current NIW model can prove from those it preserves."""
    groups = {name: [] for name in (
        "negative", "importance_only", "first_only", "positive", "deferred", "motion", "remand", "incompatible",
    )}
    for row in rows:
        if row["proceeding"] != "appeal":
            groups["motion"].append(row)
            continue
        if row["appeal"] == "remanded":
            groups["remand"].append(row)
            continue
        first = row.get("first_prong")
        importance = row["national_importance"]
        if ((first == "established" and importance == "not_established")
                or (row["appeal"] == "sustained" and "not_established" in
                    (first, importance, row["prong_two"], row["prong_three"], row["eb2"]))):
            groups["incompatible"].append(row)
        elif importance == "not_established":
            groups["negative" if first == "not_established" else "importance_only"].append(row)
        elif first == "not_established":
            groups["first_only"].append(row)
        elif (first == "established" and importance == "established"
              and row["eb2"] == "established"
              and row["prong_two"] == "established"
              and row["prong_three"] == "established"):
            groups["positive"].append(row)
        else:
            groups["deferred"].append(row)
    return groups


def identifier(row: dict[str, Any]) -> str:
    return "case_" + "".join(character if character.isalnum() else "_" for character in row["document"])


def all_prongs_established(reason: dict[str, Any]) -> bool:
    return all(finding is not None and finding["status"] == "established"
               for finding in reason["findings"].values())


def is_merits_appeal(row: dict[str, Any]) -> bool:
    return row["proceeding"] == "appeal" and row["appeal"] != "remanded"


def reasoning_coverage(rows, deferred, reasons, scope_count):
    """Check exact observation coverage over a prefix while preserving unknown findings."""
    if not 1 <= scope_count <= len(rows):
        raise ConsistencyError("Reasoning scope count exceeds the register or is not positive")
    expected = {row["document"] for row in rows[:scope_count] if is_merits_appeal(row)}
    missing = expected - reasons.keys()
    extra = reasons.keys() - expected
    if missing or extra:
        groups = [f"{label} ({len(names)}): {', '.join(sorted(names)[:5])}"
                  for label, names in (("missing", missing), ("out of scope", extra)) if names]
        raise ConsistencyError("Reasoning scope mismatch: " + "; ".join(groups))

    outcomes = dict.fromkeys(("negative_witness", "affirmative_witness", "affirmative_only", "reserved_only",
                              "ambiguous_only", "no_finding"), 0)
    per_field = {field: dict.fromkeys(("established", "not_established", "reserved",
                                      "unresolved"), 0) for field in FINDINGS}
    deferred_documents = {row["document"] for row in deferred} & expected
    deferred_details = {}
    for document, reason in reasons.items():
        statuses = set()
        for field, finding in reason["findings"].items():
            status = finding["status"] if finding is not None else "unresolved"
            statuses.add(status)
            per_field[field][status] += 1
        if document not in deferred_documents:
            continue
        if "not_established" in statuses:
            group = "negative_witness"
        elif all_prongs_established(reason):
            group = "affirmative_witness"
        elif "established" in statuses:
            group = "affirmative_only"
        elif "reserved" in statuses:
            group = "reserved_only"
        elif reason["ambiguous"]:
            group = "ambiguous_only"
        else:
            group = "no_finding"
        outcomes[group] += 1
        deferred_details[document] = group
    return {
        "scope_count": scope_count,
        "eligible_appeals": len(expected),
        "analyzed_appeals": len(reasons),
        "field_counts": per_field,
        "previously_deferred": {
            "total": len(deferred_documents),
            "counts": outcomes,
            "by_document": deferred_details,
        },
    }


def lean_source(groups: dict[str, list[dict[str, Any]]]) -> str:
    declarations = ["import USImmigration.NIW", "open Immigration"]
    for kind, records in groups.items():
        for row in records:
            if kind in ("motion", "remand", "deferred", "incompatible"):
                continue
            declarations.append(f"-- {identifier(row)} {kind}")
            if kind in ("negative", "importance_only"):
                # Failure to establish a proposition does not prove its opposite.
                conclusion = "¬ first q ∧ ¬ framework p q" if kind == "negative" else "¬ prongs q"
                proof = ("⟨noFirst, fun h => noFirst (first_required q h.2)⟩"
                         if kind == "negative" else "fun h => noFirst (first_required q h)")
                binder = "(p : Petition) " if kind == "negative" else ""
                declarations.append(
                    f"example {binder}(q : Inquiry) "
                    "(hi : q.proposal.importance = assess .insufficient) : " + conclusion + " := by\n"
                    "  have noFirst : ¬ first q := by simp [first, hi, assess]\n"
                    "  exact " + proof)
            elif kind == "first_only":
                declarations.append(
                    "example (p : Petition) (q : Inquiry) (h : ¬ first q) : ¬ framework p q := "
                    "fun hf => h (first_required q hf.2)")
            elif kind == "positive":
                declarations.append(
                    "example (p : Petition) (q : Inquiry) (hb : base p) (hf : first q) "
                    "(hs : q.positioned = .satisfied) (ht : q.waiverBenefitsUSOnBalance = .satisfied) "
                    ": framework p q := ⟨hb, hf, hs, ht⟩")
    return "\n".join(declarations) + "\n"


def reason_obligations(rows, reasons):
    by_document = {row["document"]: row for row in rows}
    sections = {"substantial_merit": "q.proposal.merit", "national_importance": "q.proposal.importance",
                "well_positioned": "q.positioned", "balancing": "q.waiverBenefitsUSOnBalance"}
    projections = {"substantial_merit": "(first_required q hf.2).1",
                   "national_importance": "(first_required q hf.2).2",
                   "well_positioned": "second_required q hf.2",
                   "balancing": "third_required q hf.2"}
    declarations = []
    counts = dict.fromkeys((*sections, "affirmative_framework"), 0)
    for document, reason in reasons.items():
        row = by_document.get(document)
        if row is None or row["sha256"] != reason["sha256"]:
            raise ConsistencyError("Reasoning provenance mismatch: " + document)
        if any(item["page"] > row["order_page"] for item in (*reason["ambiguous"], *reason["indicators"])):
            raise ConsistencyError("Reasoning pinpoint exceeds order page: " + document)
        for field, finding in reason["findings"].items():
            if finding is None:
                continue
            if not is_merits_appeal(row) or finding["page"] > row["order_page"]:
                raise ConsistencyError("Reasoning outside appeal analysis: " + document)
            if finding["status"] != "not_established":
                continue
            if row["appeal"] == "sustained":
                raise ConsistencyError("Negative finding in a sustained appeal: " + document)
            counts[field] += 1
            hypothesis = sections[field] + " = assess .insufficient"
            proof = "have affirmative := " + projections[field] + "\n  simp [h, assess] at affirmative"
            declarations.append(f"-- {identifier(row)} {field} page {finding['page']}")
            declarations.append(f"example (p : Petition) (q : Inquiry) (h : {hypothesis}) : "
                                "¬ framework p q := by\n  intro hf\n  " + proof)
        if all_prongs_established(reason):
            counts["affirmative_framework"] += 1
            declarations.append(f"-- {identifier(row)} all three Dhanasar prongs")
            declarations.append(
                "example (p : Petition) (q : Inquiry) (hb : base p)\n"
                "    (hm : q.proposal.merit = .satisfied) (hi : q.proposal.importance = .satisfied)\n"
                "    (hs : q.positioned = .satisfied) (ht : q.waiverBenefitsUSOnBalance = .satisfied)\n"
                "    : framework p q := ⟨hb, ⟨hm, hi⟩, hs, ht⟩")
    return declarations, counts


def check(rows: list[dict[str, Any]], lean: str = "lake", reasoning=None,
          reasoning_scope_count: int | None = None,
          reasoning_coverage_path: Path | None = None) -> dict[str, int]:
    groups = outcome(rows)
    if groups["incompatible"]:
        names = ", ".join(row["document"] for row in groups["incompatible"])
        raise ConsistencyError("coded findings or orders conflict: " + names)
    coverage = None
    reasons = validate_reasoning(reasoning) if reasoning is not None else {}
    if reasoning_scope_count is not None:
        if reasoning is None:
            raise ConsistencyError("A reasoning scope requires reasoning observations")
        coverage = reasoning_coverage(rows, groups["deferred"], reasons, reasoning_scope_count)
    elif reasoning_coverage_path is not None:
        raise ConsistencyError("A reasoning coverage output requires a reasoning scope")
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "AAOConsistency.lean"
        combined = lean_source(groups)
        if reasoning is not None:
            declarations, counts = reason_obligations(rows, reasons)
            combined += "\n".join(declarations) + "\n"
        source.write_text(combined, encoding="utf-8")
        subprocess.run([lean, "env", "lean", str(source)], cwd=ROOT, check=True)
    if reasoning is not None:
        for field, count in counts.items():
            print("reason_checks", field, count)
    if coverage is not None:
        print("reasoning_coverage", coverage["analyzed_appeals"], "/", coverage["eligible_appeals"])
        for group, count in coverage["previously_deferred"]["counts"].items():
            print("previously_deferred", group, count)
        if reasoning_coverage_path is not None:
            with reasoning_coverage_path.open("x", encoding="utf-8") as output:
                json.dump(coverage, output, indent=2, sort_keys=True)
                output.write("\n")
    return {name: len(records) for name, records in groups.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", default="lake", help="Lake executable for checking witnesses")
    parser.add_argument("--candidate", type=Path, help="Check an append-only Spark register")
    parser.add_argument("--csv", type=Path, help="Write one classification per decision after Lean succeeds")
    parser.add_argument("--reasons", type=Path, help="Page-cited reasoning JSON to check")
    parser.add_argument("--reasoning-scope-count", type=int,
                        help="Require reasoning for every merits appeal within this register prefix")
    parser.add_argument("--reasoning-coverage", type=Path,
                        help="Write scoped coverage JSON after Lean succeeds")
    args = parser.parse_args()
    rows = load_records()
    if args.candidate:
        candidate = json.loads(args.candidate.read_text())
        validate(candidate)
        if candidate[:len(rows)] != rows:
            raise ConsistencyError("Candidate changes existing decisions")
        print("Pending additions", len(candidate) - len(rows))
        rows = candidate
    reasoning = json.loads(args.reasons.read_text()) if args.reasons else None
    report = check(rows, args.lean, reasoning, args.reasoning_scope_count, args.reasoning_coverage)
    if args.csv:
        with args.csv.open("x", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["document", "comparison", "importance_page", "first_page", "order_page", "url"])
            for kind, group in outcome(rows).items():
                for row in group:
                    writer.writerow([row["document"], kind, row["finding_page"], row["analysis_page"],
                                     row["order_page"], url(row)])
    for key in ("negative", "importance_only", "first_only", "positive", "deferred", "motion", "remand"):
        print(key, report[key])
