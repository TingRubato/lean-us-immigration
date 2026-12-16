# AAO non-precedent decisions

[Register](../data/decisions/niw.json) · [Row comparisons](../reports/aao/comparisons.csv) · [USCIS index](https://www.uscis.gov/administrative-appeals/aao-decisions/aao-non-precedent-decisions) · [Spark observations](https://github.com/TingRubato/lean-us-immigration/tree/observations/aao)

## Reading the case browser

The [case browser](https://tingrubato.github.io/lean-us-immigration/#cases) pairs two independently selected decisions. The [summaries](../reports/aao/case-stories.json) cover all 8 established and 28 not-established second-prong labels in the 801-appeal snapshot. Each separates proposed work, evidence, AAO reasoning and appeal order. Page links refer to the official PDF. The digest identifies the reviewed version.

The labels summarize documents. A single document can address multiple activities. In [one split finding](https://tingrubato.github.io/lean-us-immigration/#NOV022022_03B5203.pdf), the adverse label concerns the school and portal only. Reserved or uncoded issues are excluded from both columns. Lean checks conditional implications of coded inputs. It does not verify narrative interpretations or predict outcomes.

## Selection and limits

The December 13, 2026 baseline contains 100 distinct publications. The four pilot annotations came from the first unfiltered index page. Spark checked those four digests and retained their original retrieval times. The B5 filter (uri_1=18, 50 results per page) returned these same four among the first 122 unique candidates. In index order, 96 more passed the NIW header, date, posture and order filters. Five failed scope checks, fifteen failed header checks, one failed posture and one failed order recognition. OCR errors can cause exclusions. An additional 23 candidates yielded 21 pending additions on the separate observations branch.

The index mixes years. The window is neither chronological nor exhaustive. Publication, appeal, OCR and wording selection affect coverage. Do not count publications as unique people or petitions. The sample cannot support approval rates. Annotations are pending review. They cannot change binding rules or formal eligibility definitions.

## Reproduce

Use Python 3.12+, Poppler and the pinned Lean toolchain from the repository root. Use fresh output paths.

```sh
python3.12 scripts/aao.py --sqlite niw.sqlite
sqlite3 niw.sqlite "SELECT proceeding, appeal, count(*) FROM decisions GROUP BY proceeding, appeal;"
python3.12 scripts/aao.py --online
lake build
python3.12 scripts/check_aao.py --csv baseline.csv
git fetch origin refs/heads/observations/aao
git show FETCH_HEAD:niw.json > /tmp/niw-candidate.json
python3.12 scripts/check_aao.py --candidate /tmp/niw-candidate.json --csv candidate.csv
```

Online verification checks the official PDF identity and SHA-256. Offline checks validate controlled fields, date/filename consistency, uniqueness and page bounds relative to the last order. Only metadata enters Git. The SQLite URL derives from the year and public B5 filename. PDF pages start at one. The header identifies the procedure. order_page locates the last order, finding_page the national importance passage, analysis_page the first-prong passage and eb2_page the classification discussion. Null pages mean no pinpoint coded.

## What Lean checks

Each row retains its document identifier in the generated Lean input. The checker imports USImmigration.NIW and checks conditional implications for arbitrary petitions and inquiries. The same implication can apply to many documents. The [baseline report](../reports/aao/comparisons.csv) links each row to its source.

| Group | Count | Interpretation |
|---|---:|---|
| negative | 23 | Separate national importance and first-prong labels agree. Given insufficient proof of importance, Lean excludes first and framework. |
| importance_only | 6 | Only the importance statement was captured. Lean excludes prongs under that assumption. |
| first_only | 19 | Only failure of prong one was captured. Lean excludes framework without inferring which component failed. |
| positive | 0 | Given all recorded prerequisites, Lean constructs framework. No approval follows. |
| deferred | 37 | No supported comparison from coded findings. |
| motion | 12 | Nine combined motions and three reconsiderations. Orders are separate. Earlier merits are outside scope. |
| remand | 3 | No final merits comparison. |

The bridge maps failure to establish national importance to assess .insufficient (undetermined). This records lack of a supported affirmative finding. It does not prove lack of real-world importance. A reserved issue remains open. A missing pattern stays unclear. The pilot records a reserved classification on November 13 and unresolved evidence on November 16. Pattern v1 only detects specific negative phrases. It does not infer merits from dismissal. The same sentence can mention both issues. Human reviewers must verify context, including whether an opinion is reporting a prior ruling. Python flags conflicting labels for review before Lean runs. No check authenticates an interpretation or predicts an outcome.

## Operations

Use the NixOS relay environment described in [STATUS](STATUS.md). Install aao.py, discover_aao.py and collect_aao.py alongside monitor.py, diff.py and relay.py. Copy the baseline to data/decisions/niw.json. Install niw-aao.service and niw-aao.timer as user units and enable the timer. At 09:05 UTC Spark scans the first two filtered pages, skips known names and retries previously excluded names. This bounded scan can miss older additions or replacements under an existing name. Run the online recheck separately for byte drift.

The checkpoint advances only after publication. The branch writer rejects a divergent prefix. Keep aao-state.json private and recover it from a verified observations register before replacing a collector. Failures to fetch or parse the index stop the run. Unsupported document patterns appear in the journal. Every successful scan writes a register-bound heartbeat, including zero additions. Spark caches reasoning for eligible appeals after the pinned 1,000 records. A backfill alone cannot attest to freshness. After a heartbeat push and again at 10:47 UTC, Actions checks the heartbeat, prefix, SHA-256 values and all eligible appeals in Lean. It uploads comparisons and opens a draft PR keyed by the digest of the cumulative pending notes. Reserved findings and raw topic mentions require human review. Publishing the notes does not promote them into the story sample.

The permissionless Spark workflow signals receipt pushes. Successful push-triggered AAO and source checks on main each request publication. At each publication and again at 11:37 UTC, Pages independently checks the last 24 hours of receipts, shows open intake and policy reviews, and archives a [rolling seven-day digest](https://tingrubato.github.io/lean-us-immigration/weekly.md). The window counts retrievals, including backfills. It compares successive available USCIS and DOJ archive hashes. Separate policy PRs cover eCFR. A failed check leaves the previous deployment visible. GitHub issues flag workflow failures. Recheck both Spark user services and dispatch the affected workflows after recovery.

## Historical backfill and reasoning review

The backfill reads the year filter values from USCIS and verifies each link against its selected year. Run one collection per year from Spark's relay directory and keep the JSONL checkpoint directory private. A subsequent run skips records already captured. Compare per-year counts and run the Lean checker before publishing. Publication takes the same lock as daily collection and appends to the existing observation register.

```sh
python3.12 scripts/backfill_aao.py --checkpoint-dir aao-backfill collect 2024 200
python3.12 scripts/backfill_aao.py --checkpoint-dir aao-backfill publish 2022 2023 2024 2025 2026
```

The sample is filtered by index order within each year. It has no random draw or population weights. Backfill progress is bounded by the page limit, publication availability and recognizability of PDF text. Records keep the original digest and retrieval time. Unfamiliar headers and orders are excluded from automated collection and appear in the job log.

The [December 13, 2026 observations checkpoint](https://github.com/TingRubato/lean-us-immigration/tree/6409cdfbcb8b90ceec2f9215f9f3177967780ade) contains 1,000 publications. The year counts are 176 in 2022, 200 in 2023, 224 in 2024, 200 in 2025 and 200 in 2026. After the 2022 index was exhausted, its shortfall was filled with eligible 2024 publications. The checker preserved the 100-record main baseline and processed 900 pending additions. It compiled 398 comparison obligations from the register and 22 more from the reasoning sample. The remainder comprise 403 deferred appeals, 179 motion decisions and 20 remands.

The enrichment is separate from the append-only observation register. It records controlled statuses, page numbers and references to evidence topics. The full run re-fetches every non-remanded B5 NIW appeal in the pinned register and verifies each PDF against its recorded SHA-256. It processes the previously deferred appeals first. Motion decisions and remands have no merits annotations in this run. Keep the checkpoint private. Retry with the same register, extraction method and checkpoint after a retrieval error.

```sh
git fetch --depth=1 origin 6409cdfbcb8b90ceec2f9215f9f3177967780ade
git show FETCH_HEAD:niw.json > /tmp/niw-scope.json
umask 077
python3.12 scripts/enrich_aao.py /tmp/niw-scope.json /tmp/niw-reasons.json \
  --all-appeals --checkpoint /tmp/niw-reasons-checkpoint.jsonl
python3.12 scripts/check_aao.py --candidate /tmp/niw-scope.json --reasons /tmp/niw-reasons.json \
  --reasoning-scope-count 1000 --reasoning-coverage /tmp/niw-reasoning-coverage.json
python3.12 scripts/compare_aao.py /tmp/niw-reasons.json --mode indicators --csv /tmp/niw-pairs.csv
```

Different coded findings on the same element and at least two shared evidence topics surface a review candidate. Open both PDF pinpoints and read the legal and procedural context. Topic matches capture vocabulary in the discussion. Fact equivalence and differences in interpretation require review. All extracted findings are pending annotations.

The [full reasoning register](../reports/aao/reasons.json) covers all 801 eligible appeals. The checker requires one annotation per eligible PDF in the pinned prefix, verifies digests and page bounds, and compiles 155 conditional checks for unestablished elements. For seven appeals with all Dhanasar elements established, Lean also checks the framework under a separate EB-2 premise. The [coverage report](../reports/aao/reasoning-coverage.json) tracks all 403 previously deferred appeals. A record goes into its first applicable group: negative witness, affirmative framework witness, partial affirmative finding, explicit reservation, ambiguous attribution, or no matched finding. A null field remains unknown. The checks concern the formal model under these coded premises. They provide no final adjudication.

| Outcome for the 403 previously deferred appeals | Appeals |
|---|---:|
| At least one unestablished element with a Lean proof | 51 |
| All Dhanasar elements established, with a Lean proof conditional on EB-2 | 7 |
| Partial affirmative findings | 10 |
| Express reservation as the strongest attributable result | 96 |
| Unresolved attribution or competing phrases | 89 |
| No recognized finding | 150 |

For example, in a previously deferred decision, AAO expressly found that positioning was unestablished and reserved balancing. The checker generates a conditional framework-exclusion proof from the positioning finding. The opinion also states that the endeavor has substantial merit, a phrasing that this automated pass left uncoded. [NOV192026_01B5203, PDF pp. 3–6](https://www.uscis.gov/sites/default/files/err/B5%20-%20Members%20of%20the%20Professions%20holding%20Advanced%20Degrees%20or%20Aliens%20of%20Exceptional%20Ability/Decisions_Issued_in_2026/NOV192026_01B5203.pdf#page=3)

The [100-appeal sample](../reports/aao/reasons-sample.json) and its [original candidate list](../reports/aao/review-candidates.csv) preserve the earlier extraction method. All eight pairs now have a [PDF-level review](../reports/aao/candidate-review.md). The current method recognizes some direct second-prong conclusions, express decisions to reserve later prongs, and prior-office attributions exposed by that review. The scheduled workflow checks the live observation register against the pinned prefix, replays Lean, reproduces the original list and uploads a separate list of unreviewed candidates from the full register.
