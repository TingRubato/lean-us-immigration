"""[INPUT]: Validated AAO observations and the compiled USImmigration NIW model.
[OUTPUT]: A bounded calibration report or a nonzero result for contradictory coding.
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


def check(rows: list[dict[str, Any]], lean: str = "lake") -> dict[str, int]:
    groups = outcome(rows)
    if groups["incompatible"]:
        names = ", ".join(row["document"] for row in groups["incompatible"])
        raise ConsistencyError("coded findings or orders conflict: " + names)
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "AAOConsistency.lean"
        source.write_text(lean_source(groups), encoding="utf-8")
        subprocess.run([lean, "env", "lean", str(source)], cwd=ROOT, check=True)
    return {name: len(records) for name, records in groups.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", default="lake", help="Lake executable for checking witnesses")
    parser.add_argument("--candidate", type=Path, help="Check an append-only Spark register")
    parser.add_argument("--csv", type=Path, help="Write one classification per decision after Lean succeeds")
    args = parser.parse_args()
    rows = load_records()
    if args.candidate:
        candidate = json.loads(args.candidate.read_text())
        validate(candidate)
        if candidate[:len(rows)] != rows:
            raise ConsistencyError("Candidate changes existing decisions")
        print("Pending additions", len(candidate) - len(rows))
        rows = candidate
    report = check(rows, args.lean)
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
