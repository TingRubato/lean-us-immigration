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
