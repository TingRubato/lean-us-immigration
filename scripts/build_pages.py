"""[INPUT]: Committed AAO reasoning and coverage reports, site assets and Git history.
[OUTPUT]: A self-contained GitHub Pages directory with validated public data.
[POS]: Stages the findings dashboard independently of live AAO collection.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import argparse
from datetime import date
import json
from pathlib import Path
import shutil
import subprocess

from aao import BASE
from check_aao import reasoning_coverage
from compare_aao import load_json, validate_reasoning
from monitor import ROOT

REPORTS = ROOT / "reports" / "aao"
RECORDS = REPORTS / "reasons.json"
COVERAGE = REPORTS / "reasoning-coverage.json"


def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()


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
        "date": date.fromisoformat(report_date).isoformat(),
        "commit": git("rev-parse", "HEAD"),
        "pdfBase": BASE,
    }


def build(destination: Path):
    payload = dashboard_data()
    destination.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink() or any(destination.iterdir()):
        raise ValueError("Pages output must be an empty directory")
    for name in ("index.html", "style.css", "app.js"):
        source = ROOT / "site" / name
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Invalid site asset: {name}")
        shutil.copyfile(source, destination / name)
    (destination / "data.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stage the AAO findings dashboard")
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
