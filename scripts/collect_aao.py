"""[INPUT]: USCIS index, approved seed and local incremental checkpoint.
[OUTPUT]: Append-only pending annotations on observations/aao.
[POS]: Independent Spark service, separate from daily policy monitoring.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from collections import Counter
import fcntl
import json
from pathlib import Path
import tempfile

from aao import load_records, validate
from discover_aao import discover, download, extract
from monitor import ROOT, SourceError, utc_now
from relay import publish

STATE = ROOT / "aao-state.json"


def extend(rows, candidates, retrieve, limit=None):
    validate(rows)
    result = rows.copy()
    seen = {row["document"] for row in rows}
    for name, day in candidates:
        if name in seen:
            continue
        seen.add(name)
        raw, stamp = retrieve(name, day)
        try:
            row = extract(name, day, raw, stamp)
        except ValueError as exc:
            print("Excluded", name, str(exc))
            continue
        result.append(row)
        if limit and len(result) >= limit:
            break
    validate(result)
    return result


def acquire(name, day):
    return download(name, day), utc_now()


def checkpoint():
    seed = load_records()
    prior = json.loads(STATE.read_text()) if STATE.exists() else seed
    validate(prior)
    if prior[:len(seed)] != seed:
        raise SourceError("Divergent collector checkpoint")
    return prior


def refresh(candidates=None, retrieve=acquire):
    with STATE.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        prior = checkpoint()
        current = extend(prior, discover(2) if candidates is None else candidates, retrieve)
        publish_checkpoint(prior, current)


def append_backfill(rows, total=None):
    validate(rows)
    with STATE.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        prior = checkpoint()
        existing = {row["document"]: row["sha256"] for row in prior}
        for row in rows:
            if row["document"] in existing and row["sha256"] != existing[row["document"]]:
                raise SourceError("Decision digest changed: " + row["document"])
        added = [row for row in rows if row["document"] not in existing]
        if total is not None:
            counts = Counter(row["decision_date"][:4] for row in prior)
            positions = {}
            for row in added:
                year = row["decision_date"][:4]
                counts[year] += 1
                positions[row["document"]] = counts[year]
            added.sort(key=lambda row: positions[row["document"]])
            if len(prior) + len(added) < total:
                raise SourceError(f"Only {len(prior) + len(added)} eligible records for target {total}")
            added = added[:max(0, total - len(prior))]
        current = prior + added
        validate(current)
        publish_checkpoint(prior, current)


def publish_checkpoint(prior, current):
    print("Prior", len(prior), "new", len(current) - len(prior))
    if STATE.exists() and prior == current:
        return
    content = json.dumps(current, indent=2) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "niw.json").write_text(content)
        publish(Path(tmp), "observations/aao")
    pending = STATE.with_suffix(".tmp")
    pending.write_text(content)
    pending.replace(STATE)


if __name__ == "__main__":
    refresh()
