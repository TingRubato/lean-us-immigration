# Research status · 2026-12-14

v0.3 [AAO baseline](aao.md) includes 88 appeals and 12 motion decisions. The 1,000-record Spark checkpoint for 2022–2026 has full reasoning coverage for its 801 non-remanded appeals. The scheduled workflow checks the pinned prefix, replays Lean and publishes reasoning coverage and candidate pairs. All eight pairs from the original sample have a PDF-level review. The v0.2 policy monitor runs separately. Legal mappings remain pending independent review. No formal release or legal sign-off.

## Daily intake

The [live explorer](https://tingrubato.github.io/lean-us-immigration/#activity) displays Chicago collection times separately from the sample date. The [1,010-record intake](https://github.com/TingRubato/lean-us-immigration/tree/5ad0ed69bcfcb94e611ca7c681b4ae97024a5441) includes ten historical additions. The rolling digest counts 811 eligible appeals. The 801-appeal case study sample remains fixed pending review. See [collection and review](aao.md) for the workflow.

## Verified scope

Lean 4.36.0 checks 53 authored theorems across 97 registered declarations. The module-wide audit covers 150 theorem constants including generated declarations. The physician route separates the undertaking, qualifying service and residence inputs. See [legal scope](legal-mapping.md) for unmodeled procedure, judicial limits and policy interpretation.

Twelve official documents have archived snapshots in data/snapshots. Six USCIS sources include Chapters 5 and 6, the policy updates index and the 2022, 2023 and 2025 alerts. The other six include two U.S. Code sections, an annual CFR reference and three precedents. The manifest joins to each record by source_id. Null dates are unresolved or document-specific.

The [eCFR Versioner](https://www.ecfr.gov/api/versioner/v1/titles.json) reported Title 8 current through December 10, with a December 7 issue date. The initial [section archive](../data/ecfr/) includes nine history entries for §204.5 and two for §204.12. These are version metadata and one extracted XML baseline per section. Title dates do not establish amendment or effective dates for individual provisions. The 2025 annual CFR file is a separate fixed reference.

## Operating the monitor

1. The [hosted fetch](https://github.com/TingRubato/lean-us-immigration/actions/runs/49146192565) received USCIS 403 responses. A NixOS systemd user timer now retrieves six canonical USCIS URLs and three DOJ precedent PDFs at 08:15 UTC. The collector publishes complete sets to [observations/uscis](https://github.com/TingRubato/lean-us-immigration/tree/observations/uscis). It never checks out remote code. A repository-specific SSH deploy key permits writes. Its private key stays outside the checkout and Nix store.
2. After a Spark receipt push and again at 10:27 UTC, Actions reads the data branch and checks source identity, URLs, hashes and timestamps. Missing, future or 24-hour-old observations fail the run. User lingering keeps the timer active after logout. An offline collector interrupts coverage. The receipt is a maintainer observation, not an agency signature.
3. Actions fetches the two U.S. Code sections and GovInfo annual edition and queries the current eCFR title index, paginated section history and dated Part 204 XML. Transient failures trigger bounded retries. When the part remains unavailable, try both sections for the same date. If XML transport still fails, Actions warns and reports history only when both live section histories exactly match intact snapshots. It leaves retrieval dates untouched. A changed history requires fresh XML. Section bytes are serialized extracts. History-only changes also produce candidates. A changed title currency date alone does not create a revision.
4. The workflow runs the full verification suite before publishing a draft. An existing open review blocks duplicate publication. A failed run needs investigation. No inference of deletion or unchanged law follows from a failure. HTML and XML issue labels are heuristic. Review changed PDFs manually.
5. The [hosted rehearsal](https://github.com/TingRubato/lean-us-immigration/actions/runs/49147106047) used two different archived alerts to exercise publication. [Draft #1](https://github.com/TingRubato/lean-us-immigration/pull/1) contained the historical comparison only and was closed unmerged. GitHub can require maintainer approval for PR workflows triggered by the Actions token. Inspect the diff before starting the separate Verify job. A genuine future amendment still requires review.

The [ordinary run](https://github.com/TingRubato/lean-us-immigration/actions/runs/49147345226) found no changes. A [repeat request](https://github.com/TingRubato/lean-us-immigration/actions/runs/49147385528) received HTTP 401 from DOJ on the hosted runner. DOJ now uses the same NixOS collection boundary as USCIS.

## Maintainer recovery

The collector runs from `~/.local/share/niw-relay` with copies of scripts/{monitor,diff,relay}.py, .github/workflows/spark.yml and corpus/manifest.json. Refresh these from reviewed commits only. In that directory build Poppler with `nix build nixpkgs#poppler-utils --out-link poppler`. Python 3.12 and Git come from the user profile. Provision a private key at keys/relay and verify the GitHub host key. Copy scripts/niw-relay.{service,timer} to ~/.config/systemd/user/. Run `systemctl --user daemon-reload`, then `systemctl --user enable --now niw-relay.timer`. The service retries after 15 minutes, up to four starts per two hours.

Check `systemctl --user list-timers niw-relay.timer` and `journalctl --user -u niw-relay.service`. Run `systemctl --user start niw-relay.service` for immediate recovery. Stop the timer before moving publication to a different host. The Mac installer is an optional fallback only.

## HTML provenance

The collector and direct fetcher apply `legal-html-v1` before storage. They drop scripts, styles, tracking frames, comments, form inputs and non-allowlisted attributes. The update index retains its entry marker. Each conversion compares normalized paragraphs and link targets with the incoming response. A mismatch stops publication. PDF and annual XML bytes remain original.

For HTML, `response_sha256` fingerprints the original HTTP body and `sha256` covers the published bytes. To reproduce a record from an independently retained response, compare its digest, run `monitor.archive_bytes(source, raw)`, then compare the archive digest. A digest alone cannot recover or authenticate an unavailable original. Offline checks verify the archive, transformation version and digest syntax. The comparison ignores navigation, footers and script content. Review layout or dynamically rendered material at the official URL. Changes confined to discarded configuration do not open drafts.

Run `python3.12 scripts/monitor.py` and `python3.12 scripts/ecfr.py` from a clean checkout for direct acquisition. Run `python3.12 scripts/verify_all.py` offline after installation. Dispatch Monitor official sources on main for immediate hosted validation. Enable rehearsal only to generate a historical exercise draft.

Future work includes physician documentary and adjustment rules, later procedure alerts, historical replay and broader AAO sampling and independent coding review.
