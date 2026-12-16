# scripts / L2
Parent [AGENTS.md](../AGENTS.md)

- backfill_aao.py collects historical strata and publishes validated checkpoint records.
- build_pages.py validates case narratives against AAO findings, checks coverage and Lean scenarios, then stages findings and theorem excerpts for GitHub Pages.
- aao_reasons.py extracts page-cited Dhanasar findings and evidence topic indicators from PDFs.
- enrich_aao.py rechecks decision hashes, prioritizes deferred merits appeals and resumes batch reasoning extraction.
- compare_aao.py finds differing coded findings among decisions with shared evidence topics.
- tests/test_aao_reasons.py exercises attribution, ambiguity and extraction.
- tests/test_enrich_aao.py exercises scope, priority, resume and incomplete retrieval.
- tests/test_compare_aao.py exercises review candidate selection and page citations.
- discover_aao.py reads the B5 index and extracts controlled findings with PDF page references.
- collect_aao.py publishes Spark heartbeats, register hashes and incremental analysis.
- activity.py validates the live register, replays Lean and builds the rolling seven-day digest.
- draft_aao.py renders page-cited intake notes for human review.
- tests/test_activity.py checks stale receipts, tampering and digest boundaries.
- tests/test_draft_aao.py checks metadata-only motions and grounded review notes.
- niw-aao.service runs the incremental collector in the user profile.
- niw-aao.timer schedules daily AAO discovery at 09:05 UTC.
- check_aao.py checks the accepted prefix, scoped reasoning coverage and conditional Lean obligations.
- tests/test_collect_aao.py exercises exclusion, order extraction and idempotence.
- tests/test_check_aao.py checks calibration coverage and contradictory findings.
- aao.py validates public decision annotations, verifies official PDF hashes and builds SQLite.
- tests/test_aao.py checks privacy, duplicate records, procedural separation and digest drift.
- monitor.py filters HTML, checks text and links, and verifies archive provenance.
- ecfr.py resolves Title 8 currency, section history and dated XML with retries and section fallback.
- tests/test_ecfr.py checks section and history validation.
- rehearse.py compares archived policy alerts for a manual draft PR exercise.
- relay.py includes the Spark workflow signal and publishes AAO metadata separately from filtered USCIS HTML and unchanged official PDFs and retrieval metadata on a separate branch.
- niw-relay.service runs the NixOS collector with a repository deploy key.
- niw-relay.timer schedules a persistent daily UTC refresh.
- install_relay.py installs the reviewed collector in the macOS user domain.
- tests/test_relay.py checks the signal, payload allowlist, receipt age, identity and completeness.
- diff.py normalizes text and emits review hints and Markdown.
- verify_all.py scans publication files for credentials and checks the register, test suite, snapshots, build and audit.
- tests/test_diff.py exercises markup, wording and binary comparisons.
- tests/test_monitor.py exercises acquisition and storage failure paths.

[PROTOCOL]: Update this header on change, then check AGENTS.md
