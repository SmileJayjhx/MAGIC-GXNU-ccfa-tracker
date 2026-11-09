# Current Experiment State

Updated (UTC): 2026-11-09 04:13 UTC

Verified at (UTC): 2026-11-09 04:13 UTC

Status: Verified local checks.

Commands: python3 -m unittest discover -s tests -v (39 passed); node --test tests/*.test.mjs (12 passed). Tests include explicit AoE conversion, date-only values, dotted PM, offset/time distinction, PR-only exception, same-URL updates after failures, invitation-only restrictions, source fallback, queue rotation and disabled Workshop API.

Browser: PR filter shows 3 items and institutional label; IJCV Open/Upcoming/Closed preserved; cross-origin journal iframe reports width=340/scroll=340 and width=680/scroll=680. Foreground tick samples approximately 999–1001 ms; these journal entries are date-only, so the iframe test checks the clock and layout. Existing precise-countdown core tests pass.

Evidence: evidence/journal-browser-validation.json; evidence/latest-run.json; evidence/test-results.json. Actual Notion clients and GitHub cloud execution: Not Verified.

2026-11-09 browser QA: default combined view shows 10 conferences and 9 journals, conference and PR cards coexist, URL scope reset works, redundant timer text is absent, refreshed snapshot has no stale-data notice. Evidence: evidence/combined-view-validation.json.
