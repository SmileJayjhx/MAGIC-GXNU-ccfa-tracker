# Current Code State

Updated (UTC): 2026-11-09 04:13 UTC

Verified at (UTC): 2026-11-09 04:13 UTC

Status: Verified. Buildless HTML/CSS/JS in dist/. Added scripts/journal_monitor.py for publisher-specific journal discovery, conservative date extraction, eligibility hints, line-hash baselines and a persistent least-recently-attempted detail queue. update_data.py integrates journal records and excludes Workshop events/discoveries when disabled.

UI supports kind=journal and mixed venue filters, CCF/institution labels, date-only cards, closed-call filtering, change feed and source coverage. Assets use version query v=3 to avoid stale browser scripts after the upgrade.

Validation: 39 Python + 12 JavaScript tests pass; updated UI and cross-origin frame exercised. Publisher 403 is an observed source limitation, not a parsing success.

Default URL has no kind/conf restriction and combines conference + journal cards. URL-scoped views show their limited venue scope and a button that removes kind/conf. Redundant per-second UI notices have been removed.
