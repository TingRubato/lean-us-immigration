"""[INPUT]: Year-specific B5 index and the Spark observation checkpoint.
[OUTPUT]: Resumable, private JSONL with controlled candidate metadata.
[POS]: Historical acquisition, independent of the daily collector.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import argparse
import json
from pathlib import Path
from discover_aao import discover, download, extract
from collect_aao import append_backfill, checkpoint
from aao import validate
from monitor import utc_now


def backfill(year, target, folder, pages):
    saved = folder / f"{year}.jsonl"
    prior = {r["document"]: r for r in checkpoint() if r["decision_date"].startswith(str(year))}
    if saved.exists():
        for line in saved.read_text().splitlines():
            row = json.loads(line)
            prior[row["document"]] = row
    hashes = {r["sha256"] for r in prior.values()}
    with saved.open("a", encoding="utf-8") as output:
        for name, day in discover(pages, year):
            if len(prior) >= target:
                break
            if name in prior:
                continue
            try:
                raw = download(name, day, strict_identity=False)
                row = extract(name, day, raw, utc_now())
            except ValueError as exc:
                print("Skipped", name, exc, flush=True)
                continue
            if row["sha256"] in hashes:
                continue
            validate([row])
            hashes.add(row["sha256"])
            prior[name] = row
            output.write(json.dumps(row) + "\n")
            output.flush()
            if len(prior) % 25 == 0:
                print(year, len(prior), flush=True)
    print("FINAL", year, len(prior), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect")
    collect.add_argument("year", type=int)
    collect.add_argument("target", type=int)
    collect.add_argument("--pages", type=int, default=18)
    publish = commands.add_parser("publish")
    publish.add_argument("years", nargs="+", type=int)
    publish.add_argument("--total", type=int)
    parser.add_argument("--checkpoint-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "publish":
        rows = [json.loads(line) for year in sorted(set(args.years))
                for line in (args.checkpoint_dir / f"{year}.jsonl").read_text().splitlines()]
        if args.total is not None and args.total < 1:
            parser.error("--total must be positive")
        append_backfill(rows, args.total)
        raise SystemExit(0)
    if args.target < 1 or args.pages < 1 or not 2005 <= args.year <= 2100:
        parser.error("Require a valid year and positive target and page limits")
    args.checkpoint_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    backfill(args.year, args.target, args.checkpoint_dir, args.pages)
