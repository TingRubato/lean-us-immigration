# scripts / L2
Parent [AGENTS.md](../AGENTS.md)

- aao.py validates public decision annotations, verifies official PDF hashes and builds SQLite.
- tests/test_aao.py checks privacy, duplicate records, procedural separation and digest drift.
- monitor.py filters HTML, checks text and links, and verifies archive provenance.
- ecfr.py resolves Title 8 currency, section history and dated XML.
- tests/test_ecfr.py checks section and history validation.
- rehearse.py compares archived policy alerts for a manual draft PR exercise.
- relay.py publishes filtered USCIS HTML and unchanged official PDFs and retrieval metadata on a separate branch.
- niw-relay.service runs the NixOS collector with a repository deploy key.
- niw-relay.timer schedules a persistent daily UTC refresh.
- install_relay.py installs the reviewed collector in the macOS user domain.
- tests/test_relay.py checks receipt age, identity and completeness.
- diff.py normalizes text and emits review hints and Markdown.
- verify_all.py scans publication files for credentials and checks the register, test suite, snapshots, build and audit.
- tests/test_diff.py exercises markup, wording and binary comparisons.
- tests/test_monitor.py exercises acquisition and storage failure paths.

[PROTOCOL]: Update this header on change, then check AGENTS.md
