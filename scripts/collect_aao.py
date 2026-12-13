"""[INPUT]: USCIS index, approved seed and local incremental checkpoint.
[OUTPUT]: Append-only pending annotations on observations/aao.
[POS]: Independent Spark service, separate from daily policy monitoring.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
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


def refresh(candidates=None, retrieve=acquire):
    seed = load_records()
    prior = json.loads(STATE.read_text()) if STATE.exists() else seed
    if prior[:len(seed)] != seed:
        raise SourceError("Divergent collector checkpoint")
    current = extend(prior, discover(2) if candidates is None else candidates, retrieve)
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
