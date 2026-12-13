"""[INPUT]: Public B5 decision metadata and optional USCIS PDF responses.
[OUTPUT]: Validated observations and a reproducible SQLite research database.
[POS]: Calibration only, independent of eligibility rules and the policy monitor.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import argparse
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time

from monitor import ROOT, SourceError, fetch

DATA = ROOT / "data/decisions/niw.json"
BASE = ("https://www.uscis.gov/sites/default/files/err/B5%20-%20Members%20of%20the%20"
        "Professions%20holding%20Advanced%20Degrees%20or%20Aliens%20of%20Exceptional%20Ability/"
        "Decisions_Issued_in_")
FIELDS = ("document", "decision_date", "retrieved_at", "sha256", "authority", "review_status",
          "proceeding", "order_page", "appeal", "reopen", "reconsider", "eb2",
          "national_importance", "prong_two", "prong_three", "analysis_page", "eb2_page",
          "first_prong", "finding_page", "coding")
ORDERS = {
    "appeal": {"appeal"},
    "combined_motion": {"reopen", "reconsider"},
    "reconsideration": {"reconsider"},
    "reopening": {"reopen"},
}
FINDINGS = {"established", "not_established", "reserved", "unclear", "not_addressed"}


def url(row):
    return BASE + row["decision_date"][:4] + "/" + row["document"]


def validate(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty decision list")
    names, hashes = set(), set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError("Unexpected decision fields")
        day = date.fromisoformat(row["decision_date"])
        stamp = datetime.strptime(row["retrieved_at"], "%Y-%m-%dT%H:%M:%SZ")
        prefix = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()[day.month - 1]
        if (day.isoformat() != row["decision_date"] or stamp.date() < day
                or not re.fullmatch(prefix + day.strftime("%d%Y") + r"_[0-9]{2}B5203\.pdf", row["document"])
                or not re.fullmatch("[0-9a-f]{64}", row["sha256"])
                or row["document"] in names or row["sha256"] in hashes):
            raise ValueError("Invalid or duplicate decision provenance")
        names.add(row["document"])
        hashes.add(row["sha256"])
        if (row["authority"] != "aao_non_precedent" or row["review_status"] != "pending"
                or row["proceeding"] not in ORDERS
                or row["coding"] not in {"pilot", "pattern_v1"}
                or type(row["order_page"]) is not int or row["order_page"] < 1):
            raise ValueError("Invalid authority, procedure or order page")
        for key in ("analysis_page", "finding_page", "eb2_page"):
            page = row[key]
            if page is not None and (type(page) is not int or not 1 <= page <= row["order_page"]):
                raise ValueError("Invalid pinpoint")
        for field in ("appeal", "reopen", "reconsider"):
            choices = {"sustained", "dismissed", "remanded"} if field == "appeal" else {"granted", "dismissed"}
            allowed = choices if field in ORDERS[row["proceeding"]] else {None}
            if row[field] not in allowed:
                raise ValueError("Order does not match proceeding")
        findings = tuple(row[k] for k in ("eb2", "national_importance", "prong_two", "prong_three", "first_prong"))
        if row["proceeding"] == "appeal":
            if any(value not in FINDINGS for value in findings):
                raise ValueError("Invalid appeal coding")
            for field, page in (("eb2", "eb2_page"), ("national_importance", "finding_page"),
                                ("first_prong", "analysis_page")):
                if row[field] not in {"unclear", "not_addressed"} and row[page] is None:
                    raise ValueError("Missing finding pinpoint")
        elif any(value is not None for value in (*findings, row["eb2_page"], row["finding_page"])):
            raise ValueError("Motion cannot supply a fresh merits observation")


def load_records(path=DATA):
    if path.is_symlink() or set(path.parent.iterdir()) != {path}:
        raise ValueError("Only the public decision register belongs in this directory")
    rows = json.loads(path.read_text(encoding="utf-8"))
    validate(rows)
    return rows


def verify_remote(row):
    source = dict(source_id=row["document"], canonical_url=url(row), format="pdf",
                  identity_terms=["Non-Precedent Decision", "Administrative Appeals Office",
                                  "National Interest Waiver", "ORDER:"])
    raw, _ = fetch(source)
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise SourceError("Decision bytes changed, review required: " + row["document"])


def build(db, rows):
    validate(rows)
    columns = [name + (" INTEGER" if name.endswith("_page") else " TEXT") for name in FIELDS]
    with db:
        db.execute("CREATE TABLE decisions (" + ", ".join(columns) +
                   ", canonical_url TEXT, PRIMARY KEY(document), UNIQUE(sha256))")
        db.executemany("INSERT INTO decisions VALUES (" + ",".join("?" for _ in range(len(FIELDS)+1)) + ")",
                       [tuple(row[k] for k in FIELDS) + (url(row),) for row in rows])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="Recheck official PDFs in memory")
    parser.add_argument("--sqlite", type=Path, help="Create a new local database")
    args = parser.parse_args()
    records = load_records()
    if args.online:
        for i, record in enumerate(records):
            if i:
                time.sleep(1)
            verify_remote(record)
            print("Verified", record["document"])
    if args.sqlite:
        args.sqlite.touch(exist_ok=False)
    with sqlite3.connect(args.sqlite or ":memory:") as connection:
        build(connection, records)
        for group in connection.execute("SELECT proceeding, count(*) FROM decisions GROUP BY proceeding"):
            print(*group)
