"""[INPUT]: Committed AAO reports and case narratives, Lean NIW definitions, site assets and Git history.
[OUTPUT]: GitHub Pages assets with validated findings and Lean-checked scenarios.
[POS]: Stages the findings dashboard independently of live AAO collection.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import argparse
from datetime import date, datetime
from itertools import product
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from aao import BASE
from check_aao import reasoning_coverage
from compare_aao import load_json, validate_reasoning
from monitor import ROOT

REPORTS = ROOT / "reports" / "aao"
RECORDS = REPORTS / "reasons.json"
COVERAGE = REPORTS / "reasoning-coverage.json"
NIW = ROOT / "USImmigration" / "NIW.lean"
THEOREMS = (
    "first_required", "second_required", "third_required", "merit_alone",
    "unresolved_importance", "prongs_cannot_replace_base", "framework_allows_denial",
)


def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()


def theorem_sources():
    source = NIW.read_text(encoding="utf-8")
    results = {}
    for name in THEOREMS:
        match = re.search(rf"^theorem {name}\b[^\n]*(?:\n[ \t]+[^\n]*)*", source, re.MULTILINE)
        if match is None:
            raise ValueError(f"Missing dashboard theorem {name}")
        results[name] = {"code": match[0], "line": source.count("\n", 0, match.start()) + 1}
    return results


def checked_scenarios():
    """Check every concrete display result before staging any dashboard assets."""
    states = {"s": ".satisfied", "u": ".undetermined", "n": ".notSatisfied"}
    cases = {}
    proofs = ["import USImmigration.NIW", "open Immigration"]
    for inputs in product(states, repeat=4):
        key = "".join(inputs)
        merit, importance, position, balance = [states[state] for state in inputs]
        inquiry = f"⟨⟨{merit}, {importance}⟩, {position}, {balance}⟩"
        first = key[:2] == "ss"
        prongs = key == "ssss"
        cases[key] = {"first": first, "prongs": prongs}
        first_sign = "" if first else "¬ "
        prong_sign = "" if prongs else "¬ "
        proofs.append(
            f"-- {key}\nexample (p : Petition) (hb : base p) :\n"
            f"    ({first_sign}first {inquiry}) ∧ ({prong_sign}prongs {inquiry}) ∧\n"
            f"    ({prong_sign}framework p {inquiry}) := by\n"
            "  simp [framework, hb, prongs, first]"
        )
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "DashboardCases.lean"
        path.write_text("\n".join(proofs) + "\n", encoding="utf-8")
        subprocess.run(["lake", "build", "USImmigration.NIW"], cwd=ROOT, check=True)
        subprocess.run(["lake", "env", "lean", str(path)], cwd=ROOT, check=True)
    print(f"Lean checked {len(cases)} dashboard scenarios")
    return cases


def validated_stories(stories, reasons):
    expected = {name: finding for name, row in reasons.items()
                if (finding := row["findings"]["well_positioned"])
                and finding["status"] in {"established", "not_established"}}
    if not isinstance(stories, dict) or stories.keys() != expected.keys():
        raise ValueError("Case stories must cover all explicit positioning findings")
    prose = {"title", "work", "evidence", "reasoning", "theme"}
    fields = prose | {"date", "pages", "order", "orderPage", "sha256", "status"}
    for name, story in stories.items():
        if not isinstance(story, dict) or story.keys() != fields:
            raise ValueError(f"Invalid story fields for {name}")
        pages = story["pages"]
        if (story["status"] != expected[name]["status"]
                or story["sha256"] != reasons[name]["sha256"]
                or story["date"] != datetime.strptime(name[:9], "%b%d%Y").date().isoformat()
                or story["order"] not in ("sustained", "dismissed")
                or any(not isinstance(story[k], str) or not story[k].strip() for k in prose)
                or type(story["orderPage"]) is not int or not isinstance(pages, list)
                or any(type(p) is not int or not 1 <= p <= story["orderPage"] for p in pages)
                or pages != sorted(set(pages)) or expected[name]["page"] not in pages):
            raise ValueError(f"Invalid story or provenance for {name}")
    return stories


def dashboard_data():
    records = load_json(RECORDS)
    reasons = validate_reasoning(records)
    coverage = load_json(COVERAGE)
    scope = coverage["scope_count"]
    if type(scope) is not int or not 0 < len(records) <= scope:
        raise ValueError("Invalid AAO register size")

    # The reasoning report contains only merits appeals. Replay the aggregate
    # over that subset, keeping the enclosing publication count from the report.
    appeals = [{"document": name, "proceeding": "appeal", "appeal": None} for name in reasons]
    deferred = [{"document": name} for name in coverage["previously_deferred"]["by_document"]]
    expected = reasoning_coverage(appeals, deferred, reasons, len(appeals))
    expected["scope_count"] = scope
    if expected != coverage:
        raise ValueError("AAO coverage disagrees with the decision findings")

    report_date = git("log", "-1", "--format=%cs", "--", str(RECORDS), str(COVERAGE))
    return {
        "coverage": coverage,
        "records": records,
        "cases": validated_stories(load_json(REPORTS / "case-stories.json"), reasons),
        "date": date.fromisoformat(report_date).isoformat(),
        "commit": git("rev-parse", "HEAD"),
        "pdfBase": BASE,
        "leanCases": checked_scenarios(),
        "theorems": theorem_sources(),
    }


def build(destination: Path, activity: Path | None = None):
    payload = dashboard_data()
    destination.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink() or any(destination.iterdir()):
        raise ValueError("Pages output must be an empty directory")
    if activity:
        payload["activity"] = load_json(activity / "activity.json")
        shutil.copyfile(activity / "weekly.md", destination / "weekly.md")
    for name in ("index.html", "style.css", "app.js"):
        source = ROOT / "site" / name
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Invalid site asset: {name}")
        shutil.copyfile(source, destination / name)
    (destination / "data.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stage the AAO findings dashboard")
    parser.add_argument("output", type=Path)
    parser.add_argument("--activity", type=Path)
    args = parser.parse_args()
    build(args.output, args.activity)
