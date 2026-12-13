# Research status · 2026-12-13

v0.2 monitoring implementation. Legal mappings remain pending independent review. No formal release or legal sign-off.

## Verified scope

Lean 4.36.0 checks 53 authored theorems across 97 registered declarations. The module-wide audit covers 150 theorem constants including generated declarations. The physician route separates the undertaking, qualifying service and residence inputs. See [legal scope](legal-mapping.md) for unmodeled procedure, judicial limits and policy interpretation.

Twelve official documents have raw snapshots in data/snapshots. Six USCIS sources include Chapters 5 and 6, the policy updates index and the 2022, 2023 and 2025 alerts. The other six include two U.S. Code sections, an annual CFR reference and three precedents. The manifest joins to each record by source_id. Null dates are unresolved or document-specific.

The [eCFR Versioner](https://www.ecfr.gov/api/versioner/v1/titles.json) reported Title 8 current through December 10, with a December 7 issue date. The initial [section archive](../data/ecfr/) includes nine history entries for §204.5 and two for §204.12. These are version metadata and one extracted XML baseline per section. Title dates do not establish amendment or effective dates for individual provisions. The 2025 annual CFR file is a separate fixed reference.

## Operating the monitor

1. The [hosted fetch](https://github.com/TingRubato/lean-us-immigration/actions/runs/49146192565) received USCIS 403 responses. A local macOS LaunchAgent now retrieves six canonical USCIS URLs and three DOJ precedent PDFs at 03:15 local time. The collector publishes complete sets to [observations/uscis](https://github.com/TingRubato/lean-us-immigration/tree/observations/uscis). It never checks out remote code. Its GitHub CLI login needs push access. No tokens are stored in the agent configuration.
2. At 10:27 UTC, Actions reads the data branch and checks source identity, URLs, hashes and timestamps. Missing, future or 24-hour-old observations fail the run. A logged-out or offline Mac can interrupt coverage. The receipt is a maintainer observation, not an agency signature.
3. Actions fetches the two U.S. Code sections and GovInfo annual edition and queries the current eCFR title index, paginated section history and dated Part 204 XML. Section bytes are serialized extracts. History-only changes also produce candidates. A changed title currency date alone does not create a revision.
4. The workflow runs the full verification suite before publishing a draft. An existing open review blocks duplicate publication. A failed run needs investigation. No inference of deletion or unchanged law follows from a failure. HTML and XML issue labels are heuristic. Review changed PDFs manually.
5. The [hosted rehearsal](https://github.com/TingRubato/lean-us-immigration/actions/runs/49147106047) used two different archived alerts to exercise publication. [Draft #1](https://github.com/TingRubato/lean-us-immigration/pull/1) contained the historical comparison only and was closed unmerged. GitHub can require maintainer approval for PR workflows triggered by the Actions token. Inspect the diff before starting the separate Verify job. A genuine future amendment still requires review.

The [ordinary run](https://github.com/TingRubato/lean-us-immigration/actions/runs/49147345226) found no changes. A [repeat request](https://github.com/TingRubato/lean-us-immigration/actions/runs/49147385528) received HTTP 401 from DOJ on the hosted runner. DOJ now uses the same local collection boundary as USCIS.

## Maintainer recovery

Install or refresh the isolated local copy after reviewing collector or source changes with `python3.12 scripts/install_relay.py`. It starts immediately and reads the TingRubato account from GitHub CLI. The installed scripts and logs live under `~/Library/Application Support/org.tingrubato.lean-us-immigration.uscis/`. The plist is in `~/Library/LaunchAgents/` under the same label. Disable with `launchctl disable gui/$(id -u)/org.tingrubato.lean-us-immigration.uscis` and unload with `launchctl bootout gui/$(id -u)/org.tingrubato.lean-us-immigration.uscis`.

Run `python3.12 scripts/monitor.py` and `python3.12 scripts/ecfr.py` from a clean checkout for direct acquisition. Run `python3.12 scripts/verify_all.py` offline after installation. Dispatch Monitor official sources on main for immediate hosted validation. Enable rehearsal only to generate a historical exercise draft.

Future work includes physician documentary and adjustment rules, later procedure alerts, historical replay and non-precedent AAO calibration.
