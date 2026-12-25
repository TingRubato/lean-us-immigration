# Research contract

English is the implementation language. Maintain English and Simplified Chinese introductions and roadmaps.
Run `python3.12 scripts/verify_all.py` before publication. Use only public official materials and synthetic examples.

## Legal interpretation

Map each semantic declaration to a pinpoint in docs/legal-mapping.md and a source in the corpus register where captured. Record interpretation choices and alternatives. Never narrow coverage to make a proof succeed.

Separate statutes, regulations, binding judicial precedent, administrative precedent, agency guidance, non-precedent decisions, proposed legislation, proposed rules and secondary commentary. Resolve forum, jurisdiction, issue, applicable date, amendments and supersession before applying an authority. The Policy Manual is agency guidance. Non-precedent decisions support calibration only. Proposals cannot activate a rule.

Separate statutory classification, regulatory eligibility, evidentiary requirements, evidentiary sufficiency, proof standard, discretionary determination, procedural admissibility and final adjudication. Preserve unknown facts, insufficient evidence and affirmative negative findings separately. No implication from eligibility to approval.

Keep substantial merit, national importance, positioning, exceptional ability, U.S. benefit and preponderance qualitative. Do not invent thresholds for publications, citations, letters, salary or financing. Do not estimate approval probabilities. Use numeric gates only with express authority.

Classify findings by FindingKind. Distinguish deliberate discretion, ambiguity, temporal scope and policy change from defects. Record counterexample assumptions and preserve competing readings.

## Proof and publication

Use kernel-checked proofs and universal statements with boundary cases. No sorry, admit, native_decide, custom axioms or recursion-limit overrides. Audit all theorems with Audit.lean. Only propext, Classical.choice and Quot.sound are permitted. Validate every historical hash offline. Acquisition failures are errors. Machine changes remain pending until human review. Do not include personal files, tokens or case records.

## Map

- Lean 4.36.0 and Lake load USImmigration.lean and USImmigration/. Audit.lean inspects the imported environment.
- Python 3.12+ scripts/ verify corpus/manifest.json and data/snapshots/. Changes produce data/changes/ and reports/policy-changes/.
- data/decisions/ contains AAO non-precedent annotations for SQLite and Lean comparisons. observations/aao carries pending additions. reports/aao/ contains comparison results, page-cited reasoning and candidate pairs.
- data/ecfr/ stores dated Title 8 sections and version history. The observations/uscis branch supplies USCIS and DOJ captures to the monitor.
- site/ reports daily collection health, compares case stories and visualizes AAO findings and Lean scenarios. scripts/build_pages.py validates the reports and stages the GitHub Pages dashboard.
- docs/ records research scope and bilingual milestones. .github/workflows/ runs verification, daily monitoring, metadata triage and commit-specific DeepSeek review checks.

## Code Review Rules

### Formalization and publication
Flag proofs that silently narrow legal scope, lose authority dates or elevate non-precedent decisions into rules. Keep machine observations pending human review and verify source mappings before publication.
