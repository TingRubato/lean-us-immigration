# Research status · 2026-12-13

v0.1 research preview and v0.2 monitoring foundation. No reviewed release or legal sign-off.

- Lean 4.36.0 builds the general NIW model. The declaration register covers 70 declarations including 37 authored theorems. Lean also creates auxiliary theorems. The module-wide audit checks 113 theorem constants.
- Nine official snapshots were acquired, checked and fetched again locally with identical hashes. The manifest joins to each timestamped record by source_id. Dates left null are unresolved or document-specific. Human review is pending.
- The live USCIS chapter displayed December 9, 2026. Direct eCFR automation encountered an access challenge. GovInfo's 2025 annual edition is a fixed regulation reference. Monitoring that file cannot discover later amendments. See [legal scope](legal-mapping.md) for independent eCFR review and later procedural alerts.
- Daily checks at 10:27 UTC compare the registered URLs. Changed bytes produce review candidates. HTML and XML comparisons use normalized paragraphs and heuristic issue labels. PDF changes require manual comparison. Layout hints cannot rule out a substantive edit. No live changed-source PR has been validated yet.
- Next review priorities are physician NIWs, the procedural alerts, evidence equivalence, jurisdiction-specific authorities and current regulatory version discovery. Congressional proposals, rulemaking and non-precedent AAO ingestion are future work.

## Hosted acquisition

The [first hosted monitor run](https://github.com/TingRubato/lean-us-immigration/actions/runs/49146192565) verified the local archive and fetched six unchanged sources. USCIS denied the chapter and both alert requests with HTTP 403. The job failed explicitly with no deletion, no candidate and no PR. This leaves a gap in daily USCIS coverage. Do not infer that USCIS policy remained unchanged.

A maintainer with normal access can run the same collector from a clean checkout, then verify the candidate and submit the resulting data and reports for review. Do not bypass access restrictions. Until an authorized scheduled host or official feed is available, treat successful local acquisition as a point-in-time observation only.
