# AAO non-precedent decisions

[Register](../data/decisions/niw.json) · [Row comparisons](../reports/aao/comparisons.csv) · [USCIS index](https://www.uscis.gov/administrative-appeals/aao-decisions/aao-non-precedent-decisions) · [Spark observations](https://github.com/TingRubato/lean-us-immigration/tree/observations/aao)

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

The checkpoint advances only after publication. The branch writer rejects a divergent prefix. Keep aao-state.json private and recover it from a verified observations register before replacing a collector. Failures to fetch or parse the index stop the run. Unsupported document patterns appear in the journal. A no-change run leaves the branch untouched. Check timer health independently. At 10:47 UTC the read-only Actions job checks the latest available JSON against main and uploads a comparison CSV. It cannot establish collector freshness. Review changes before updating the baseline. No automatic merge or legal rule activation occurs.

## Historical backfill and reasoning review

The backfill reads the year filter values from USCIS and verifies each link against its selected year. Run one collection per year from Spark's relay directory and keep the JSONL checkpoint directory private. A subsequent run skips records already captured. Compare per-year counts and run the Lean checker before publishing. Publication takes the same lock as daily collection and appends to the existing observation register.

```sh
python3.12 scripts/backfill_aao.py --checkpoint-dir aao-backfill collect 2024 200
python3.12 scripts/backfill_aao.py --checkpoint-dir aao-backfill publish 2022 2023 2024 2025 2026
```

The sample is filtered by index order within each year. It has no random draw or population weights. Backfill progress is bounded by the page limit, publication availability and recognizability of PDF text. Records keep the original digest and retrieval time. Unfamiliar headers and orders are excluded from automated collection and appear in the job log.

The [December 13, 2026 observations checkpoint](https://github.com/TingRubato/lean-us-immigration/tree/6409cdfbcb8b90ceec2f9215f9f3177967780ade) contains 1,000 publications. The year counts are 176 in 2022, 200 in 2023, 224 in 2024, 200 in 2025 and 200 in 2026. After the 2022 index was exhausted, its shortfall was filled with eligible 2024 publications. The checker preserved the 100-record main baseline and processed 900 pending additions. It compiled 398 comparison obligations from the register and 22 more from the reasoning sample. The remainder comprise 403 deferred appeals, 179 motion decisions and 20 remands.

Use the reasoning extractor on a hash-verified subset before comparing decisions. The enrichment is separate from the append-only observation register. It records controlled statuses, page numbers and references to evidence topics. The default sample includes up to 20 merits appeals per year and puts sustained appeals first to exercise positive finding extraction.

```sh
python3.12 scripts/enrich_aao.py /tmp/niw-candidate.json /tmp/niw-reasons.jsonl
python3.12 -c 'import json,sys; json.dump([json.loads(line) for line in sys.stdin], sys.stdout)' \
  < /tmp/niw-reasons.jsonl > /tmp/niw-reasons.json
python3.12 scripts/check_aao.py --candidate /tmp/niw-candidate.json --reasons /tmp/niw-reasons.json
python3.12 scripts/compare_aao.py /tmp/niw-reasons.json --mode indicators --csv /tmp/niw-pairs.csv
```

Different coded findings on the same element and at least two shared evidence topics surface a review candidate. Open both PDF pinpoints and read the legal and procedural context. Topic matches capture vocabulary in the discussion. Fact equivalence and differences in interpretation require review. All extracted findings are pending annotations.

The [100-appeal reasoning sample](../reports/aao/reasons-sample.json) records 20 appeals per year. Spark retrieved each official PDF again and verified its recorded SHA-256 before extracting page pinpoints. The [eight candidate pairs](../reports/aao/review-candidates.csv) differ on national importance and share at least two evidence topics. The scheduled workflow replays Lean and reproduces the CSV from the committed reasoning sample.

One pair received a PDF-level review. Both appeals discuss proposed cancer research and support letters. In the December 17, 2024 decision, AAO accepted national importance for proposed breast-cancer biomarker research. The letters addressed the proposed work in the United States (PDF page 2). In the November 9, 2026 decision, AAO found national importance unestablished. The letters discussed prior research and did not explain the proposed trials or their broader implications (PDF pages 2–4). The different treatment is consistent with a shared inquiry into the prospective impact of the specific endeavor. [December 17 decision, page 2](https://www.uscis.gov/sites/default/files/err/B5%20-%20Members%20of%20the%20Professions%20holding%20Advanced%20Degrees%20or%20Aliens%20of%20Exceptional%20Ability/Decisions_Issued_in_2024/DEC172024_04B5203.pdf#page=2) · [November 9 decision, page 2](https://www.uscis.gov/sites/default/files/err/B5%20-%20Members%20of%20the%20Professions%20holding%20Advanced%20Degrees%20or%20Aliens%20of%20Exceptional%20Ability/Decisions_Issued_in_2026/NOV092026_03B5203.pdf#page=2)
