# AAO non-precedent decisions · pilot

The [USCIS AAO index](https://www.uscis.gov/administrative-appeals/aao-decisions/aao-non-precedent-decisions) is the sampling frame. On December 13, 2026 we took all four B5 PDF links on its first unfiltered page. Each document identified an I-140 national interest waiver proceeding. The page changes over time. The [frozen list](../data/decisions/niw.json) identifies the selections by official filename, UTC retrieval time and PDF SHA-256. The reader derives the agency URL from the B5 directory, year and filename.

These are four publications. Parties and underlying petitions are not linked or counted. Index position, publication, appeals and motion practice all select the sample. It cannot estimate approval rates or represent all petitions, all appeals or a date range. Each annotation awaits independent review. No record changes Lean predicates, official policy or authority precedence.

## Reproduce

Run from the repository root with Python 3.12 and Poppler.

```sh
python3.12 scripts/aao.py
python3.12 scripts/aao.py --online
python3.12 scripts/aao.py --sqlite niw.sqlite
sqlite3 niw.sqlite "SELECT document, national_importance, prong_two, prong_three FROM decisions WHERE proceeding='appeal';"
```

Offline validation checks structure, duplicate filenames and digests, dates, procedure and page bounds. Online verification downloads the pinned official PDFs in memory and checks identity and byte hashes. Changed bytes require separate review. Neither check verifies legal interpretation. The export requires a fresh path. This pilot uses manual selection and coding, independent of daily policy monitoring.

## Reading the rows

Page numbers count PDF pages starting at one. Page 1 identifies the procedure. Read the disposition at order_page and the reasoning at analysis_page. For appeals, eb2_page locates the classification discussion. NOV132026_01 reserves classification on pp. 5–6. NOV162026_01 questions degree equivalency on pp. 2–3. The latter is coded unclear. Both opinions reserve the remaining prongs. National importance captures one element of prong one. Substantial merit is outside this pilot.

The appeal, reopen and reconsider fields track separate orders. A combined motion occupies one row with two orders. Null means outside this observation scope. Motion rows leave merits empty even when discussing an earlier decision. Reserved means expressly left open. Unclear marks unresolved evidence or interpretation. Not addressed means no discussion identified. Not established records failure of proof without asserting the contrary fact. Established records an affirmative finding.

To add a record, inspect the official header, reasons and every order. Record only controlled values, page references, retrieval metadata and digest. Keep PDFs, extracted text, personal details and internal case numbers out of Git. Check the online digest and request independent review. Extend the schema and tests first if a disposition cannot be represented.
