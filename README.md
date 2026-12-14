# lean-us-immigration

[简体中文](README.zh-CN.md) · [Interactive findings](https://tingrubato.github.io/lean-us-immigration/) · [Legal mapping](docs/legal-mapping.md) · [Status](docs/STATUS.md) · [Roadmap](docs/ROADMAP.md)

Open-source formal verification and policy change tracking for U.S. immigration law, starting with general and physician EB-2 National Interest Waivers.

**Research only.** This project provides no individual legal advice or approval predictions. Lean checks implications of explicit assumptions. Humans evaluate the law, facts and evidence.

## Reproduce

Install [elan](https://github.com/leanprover/elan), Poppler (pdftotext) and Python 3.12 or newer. From the repository root run

```sh
python3.12 scripts/verify_all.py
```

The first run downloads Lean 4.36.0 through elan. There are no external Lake or Python package dependencies. Subsequent verification runs offline. It checks declaration mappings, regression tests, snapshot integrity, the build and transitive axiom dependencies. Run `python3.12 scripts/monitor.py` and `python3.12 scripts/ecfr.py` separately to acquire live sources.

## Read a proof

[EB2.lean](USImmigration/EB2.lean) distinguishes meeting three listed evidence categories from the final merits finding. In `minimum_without_merits`, any category record meeting the minimum admits a synthetic example without the substantive finding. Comparable evidence remains a separate path.

[NIW.lean](USImmigration/NIW.lean) combines the underlying classification with the three Dhanasar findings. `framework_allows_denial` exhibits a decision consistent with those inputs and unfavorable discretion. The model leaves weighing to reviewers. It contains no hidden score.

[Physician.lean](USImmigration/Physician.lean) separates the statutory physician waiver from the service required before residence.

## Review a change

Start with the [source register](corpus/manifest.json). Match the source ID to timestamped metadata and filtered HTML or original PDF/XML bytes in data/snapshots. Daily Actions runs produce review candidates. USCIS and DOJ collection depends on a scheduled NixOS collector. Actions rejects stale receipts and retrieves [current eCFR sections](data/ecfr/) directly. See [operations and limitations](docs/STATUS.md). Inspect both versions, legal authority, effective date and affected cases before proposing model changes. See [contributing](CONTRIBUTING.md) and [source terms](NOTICE).

## AAO research pilot

[Explore 100 public NIW decisions and their Lean comparisons](docs/aao.md) with page references and SQLite export. All annotations are pending review.
