"""[INPUT]: Validated decision records and official PDF responses.
[OUTPUT]: Page-cited findings and evidence topic indicators as JSON.
[POS]: Builds a review artifact without changing the observation register.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import argparse
from collections import defaultdict
from pathlib import Path
import hashlib
import json

from aao import validate
from aao_reasons import extract_reasons
from discover_aao import download
from monitor import SourceError


def sample(rows, per_year):
    by_year = defaultdict(list)
    for row in rows:
        if row["proceeding"] == "appeal" and row["appeal"] != "remanded":
            by_year[row["decision_date"][:4]].append(row)
    for year in sorted(by_year):
        # Include sustained appeals where available to test the positive extractor.
        portion = sorted(by_year[year], key=lambda row: row["appeal"] != "sustained")
        yield from portion[:per_year]


def collect(rows, output):
    for row in rows:
        raw = download(row["document"], row["decision_date"])
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise SourceError("Changed decision: " + row["document"])
        reasons = extract_reasons(row, raw)
        output.write(json.dumps(reasons) + "\n")
        output.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--per-year", type=int, default=20)
    args = parser.parse_args()
    if args.per_year < 1:
        parser.error("--per-year must be positive")
    records = json.loads(args.register.read_text())
    validate(records)
    with args.output.open("x", encoding="utf-8") as stream:
        collect(sample(records, args.per_year), stream)
