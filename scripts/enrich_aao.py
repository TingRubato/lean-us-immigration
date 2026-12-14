"""[INPUT]: Validated decision records and official PDF responses.
[OUTPUT]: Page-cited findings and evidence topic indicators as JSON.
[POS]: Builds a review artifact without changing the observation register.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json

from aao import validate
from aao_reasons import METHOD, extract_reasons
from check_aao import is_merits_appeal, outcome
from compare_aao import validate_reasoning
from discover_aao import download
from monitor import SourceError


def sample(rows, per_year):
    by_year = defaultdict(list)
    for row in rows:
        if is_merits_appeal(row):
            by_year[row["decision_date"][:4]].append(row)
    for year in sorted(by_year):
        # Include sustained appeals where available to test the positive extractor.
        portion = sorted(by_year[year], key=lambda row: row["appeal"] != "sustained")
        yield from portion[:per_year]


def analysis_order(rows):
    deferred = {row["document"] for row in outcome(rows)["deferred"]}
    appeals = [row for row in rows if is_merits_appeal(row)]
    return sorted(appeals, key=lambda row: row["document"] not in deferred)


def retrieve_reason(row):
    # The register binds the exact previously vetted bytes, including OCR variants.
    raw = download(row["document"], row["decision_date"], strict_identity=False)
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise SourceError("Changed decision: " + row["document"])
    return extract_reasons(row, raw)


def collect(rows, output):
    for row in rows:
        output.write(json.dumps(retrieve_reason(row)) + "\n")
        output.flush()


def collect_all(rows, destination, checkpoint, workers):
    ordered = analysis_order(rows)
    expected = {row["document"]: row["sha256"] for row in ordered}
    observations = validate_reasoning(
        [json.loads(line) for line in checkpoint.read_text().splitlines()] if checkpoint.exists() else []
    )
    for name, reason in observations.items():
        if expected.get(name) != reason["sha256"] or reason["method"] != METHOD:
            raise SourceError("Checkpoint differs from decision register: " + name)
    missing = [row for row in ordered if row["document"] not in observations]
    failed = []
    with checkpoint.open("a", encoding="utf-8") as stream, ThreadPoolExecutor(workers) as pool:
        for start in range(0, len(missing), workers):
            batch = missing[start:start + workers]
            futures = [pool.submit(retrieve_reason, row) for row in batch]
            restricted = False
            for row, future in zip(batch, futures):
                name = row["document"]
                try:
                    reason = future.result()
                    validate_reasoning([reason])
                except (ValueError, SourceError) as error:
                    print("Failed", name, error, flush=True)
                    failed.append(name)
                    restricted |= "HTTP Error 403" in str(error) or "HTTP Error 429" in str(error)
                    continue
                stream.write(json.dumps(reason, separators=(",", ":")) + "\n")
                stream.flush()
                observations[name] = reason
                if len(observations) % 25 == 0:
                    print(f"Verified {len(observations)}/{len(ordered)}", flush=True)
            if restricted:
                raise SourceError("Official source restricted access. Checkpoint retained.")
    if failed:
        raise SourceError(f"{len(failed)} documents need retrieval or extraction review. Checkpoint retained.")
    with destination.open("x", encoding="utf-8") as output:
        output.write("[\n" + ",\n".join(json.dumps(observations[name], separators=(",", ":"))
                                        for name in sorted(expected)) + "\n]\n")
    print(f"Verified {len(observations)}/{len(ordered)}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--per-year", type=int, default=20)
    parser.add_argument("--all-appeals", action="store_true")
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    if args.per_year < 1:
        parser.error("--per-year must be positive")
    records = json.loads(args.register.read_text())
    validate(records)
    if args.all_appeals:
        if args.checkpoint is None or args.checkpoint.resolve() == args.output.resolve() or args.output.exists():
            parser.error("--all-appeals requires a separate checkpoint and a fresh output path")
        collect_all(records, args.output, args.checkpoint, args.workers)
    else:
        with args.output.open("x", encoding="utf-8") as stream:
            collect(sample(records, args.per_year), stream)
