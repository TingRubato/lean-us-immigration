"""[INPUT]: Data-only Git observation refs, pinned AAO register and open review PRs.
[OUTPUT]: Freshness-checked daily counts, Markdown digest and pending case notes.
[POS]: Shared trust boundary for the AAO workflow and GitHub Pages.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from aao import validate
from check_aao import check, is_merits_appeal
from draft_aao import write_drafts, order_label
from monitor import ROOT, load_manifest, observed, uses_relay

PIN = "6409cdfbcb8b90ceec2f9215f9f3177967780ade"
AAO = "origin/observations/aao"
POLICY = "origin/observations/uscis"
REPO = "https://github.com/TingRubato/lean-us-immigration"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def read(ref, name):
    return git("show", f"{ref}:{name}")


def timestamp(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def heartbeat(raw, receipt, now):
    rows = json.loads(raw)
    validate(rows)
    if (type(receipt["count"]) is not int or receipt["count"] != len(rows)
            or type(receipt["added"]) is not int or not 0 <= receipt["added"] <= len(rows)
            or receipt["sha256"] != sha256(raw).hexdigest()):
        raise ValueError("AAO heartbeat does not match the register")
    stamp = timestamp(receipt["checked_at"])
    if not timedelta() <= now - stamp < timedelta(days=1):
        raise ValueError("Stale or future Spark AAO heartbeat")
    if any(timestamp(row["retrieved_at"]) > stamp for row in rows):
        raise ValueError("Observation postdates its heartbeat")
    return rows


def aao_batch(now, output):
    receipt = json.loads(read(AAO, "heartbeat.json"))
    raw = read(AAO, "niw.json")
    rows = heartbeat(raw, receipt, now)
    scope = json.loads(read(PIN, "niw.json"))
    if len(scope) != 1000 or rows[:len(scope)] != scope:
        raise ValueError("Spark register diverged from the pinned prefix")
    pending = rows[len(scope):]
    incremental = json.loads(read(AAO, "incremental.json"))
    reasons = json.loads((ROOT / "reports/aao/reasons.json").read_text()) + incremental
    check(rows, reasoning=reasons, reasoning_scope_count=len(rows))
    write_drafts(pending, incremental, output / "pending.md")
    (output / "niw.json").write_bytes(raw)
    return rows, receipt, pending, reasons


def agency(now, since):
    sources = [s for s in load_manifest() if uses_relay(s)]
    stamps = []
    with tempfile.TemporaryDirectory() as folder:
        directory = Path(folder)
        (directory / "receipt.json").write_bytes(read(POLICY, "receipt.json"))
        for source in sources:
            name = source["source_id"] + ".bin"
            (directory / name).write_bytes(read(POLICY, name))
            stamps.append(observed(source, directory, now)[2])
    changed = set()
    newer = json.loads(read(POLICY, "receipt.json"))
    for ref in git("rev-list", "--first-parent", POLICY).decode().splitlines()[1:]:
        older = json.loads(read(ref, "receipt.json"))
        for source in sources:
            key = source["source_id"]
            if key in newer and key in older and timestamp(newer[key]["retrieved_at"]) >= since:
                if older[key]["sha256"] != newer[key]["sha256"]:
                    changed.add(key)
        if max(timestamp(item["retrieved_at"]) for item in older.values()) < since:
            break
        newer = older
    return min(stamps), len(sources), sorted(changed)


def digest(activity):
    week = activity["week"]
    lines = ["# Weekly NIW research digest", "", f'Seven days ending {week["end"]} UTC.',
             f'{week["new"]} records collected, including historical imports. '
             f'{week["analyzed"]} merits appeals analyzed. '
             f'{activity["pending"]} records beyond the published sample.', "",
             "## Extracted findings in this intake", ""]
    for key, counts in week["findings"].items():
        lines.append(f'- {key.replace("_", " ")} — {counts["established"]} established, '
                     f'{counts["not_established"]} not established, '
                     f'{counts["reserved"]} reserved, {counts["unresolved"]} unresolved.')
    lines += ["", "## USCIS and DOJ archive changes", "",
              ", ".join(week["changes"]) or "No changed source digests in the available receipts.",
              "", "Byte changes require review. Findings are machine-coded and non-precedential.",
              "", "## Open reviews", ""]
    lines.extend(f'- [{r["title"]}]({r["url"]})' for r in activity["reviews"])
    return "\n".join(lines) + "\n"


def summarize(batch, now, reviews):
    rows, receipt, pending, reasons = batch
    since = now - timedelta(days=7)
    stamp, count, changes = agency(now, since)
    recent = sorted((r for r in rows if timestamp(r["retrieved_at"]) >= since),
                    key=lambda r: r["retrieved_at"], reverse=True)
    names = {r["document"] for r in recent if is_merits_appeal(r)}
    findings = {}
    for field in reasons[0]["findings"]:
        counts = Counter((r["findings"][field] or {}).get("status", "unresolved")
                         for r in reasons if r["document"] in names)
        findings[field] = {k: counts[k] for k in ("established", "not_established", "reserved", "unresolved")}
    links = []
    for pr in reviews:
        if pr["headRefName"].startswith(("monitor/sources-", "monitor/aao-")) and type(pr["number"]) is int:
            title = "AAO intake" if pr["headRefName"].startswith("monitor/aao-") else "Official sources"
            links.append(dict(title=f'{title} #{pr["number"]}', url=f'{REPO}/pull/{pr["number"]}'))
    return dict(aaoAt=receipt["checked_at"], policyAt=stamp, total=len(rows), added=receipt["added"],
                pending=len(pending), sources=count, reviews=links,
                week=dict(start=since.strftime("%Y-%m-%d %H:%M UTC"), end=now.strftime("%Y-%m-%d %H:%M"),
                          new=len(recent), analyzed=len(names), changes=changes, findings=findings),
                decisions=[dict(document=r["document"], date=r["decision_date"], order=order_label(r))
                           for r in recent[:10]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--reviews", type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True)
    now = datetime.now(UTC)
    batch = aao_batch(now, args.output)
    if args.reviews:
        activity = summarize(batch, now, json.loads(args.reviews.read_text()))
        (args.output / "activity.json").write_text(json.dumps(activity))
        (args.output / "weekly.md").write_text(digest(activity))
