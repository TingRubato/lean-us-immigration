# Contributing

Use public official sources only. Open an issue with the pinpoint, version, applicable forum, competing readings and a synthetic example. Distinguish legal claims from engineering assumptions. Provide the source ID and hash for archived text.

For rule changes, update docs/legal-mapping.md, add a universal theorem and test a boundary or countermodel. Run `python3.12 scripts/verify_all.py`. State the verification result and outstanding legal questions in the PR.

For a monitoring PR, inspect source authenticity, scope, effective dates, rescissions, page layout and any omitted text. Reject incomplete snapshots. Record the reviewer conclusion separately from machine hints. Review any resulting model change in its own PR. Never merge a change solely because verification passed.

## PR review and publishing

After Verify finishes on a pull request, Review gate sends the commit diff to DeepSeek V4 Pro. Only submit public material. The `ai-review` status links to the run. Fix any blocking findings and push to the same PR for another review. If the service fails, a maintainer can run Review gate from main with the PR number.

A clean review does not approve a machine observation. Leave monitoring PRs in draft until a human checks the source and records the conclusion.

For a reviewed change, a maintainer can enable GitHub auto-merge. Both `verify` and `ai-review` must pass on an up-to-date branch with all conversations resolved. After merge, a successful Verify run on main triggers Publish findings for the Pages explorer and digest.
