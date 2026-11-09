# Decisions

Updated (UTC): 2026-11-07 08:07 UTC

Verified at (UTC): 2026-11-07 08:07 UTC

Status: Accepted.

1. Keep the static Notion widget and scheduled GitHub Pages updater; no server database or model API is required.
2. Normalize confirmed timestamps to UTC; render Asia/Shanghai and recalculate every second. Preserve date-only values without invented midnight/AoE.
3. Supersedes the previous Workshop focus: Workshop tracking is disabled at user request. Main conferences and existing official tracks remain.
4. Monitor all subjects within the chosen journal registry. Use explicit publisher identity, not research-topic keywords. PR is an explicit institutional-A exception while retaining its CCF B rank.
5. Track both newly indexed calls and same-URL content changes. Persist hashes and last-attempt metadata in published JSON; do not publish full source bodies.
6. Keep detail reads bounded to 32 per run, favor non-closed items and rotate the rest. State this cadence in the UI/docs rather than promising every detail every six hours.
7. ScienceDirect currently blocks PR/AI reads. Retain failures, retry normally, and supplement PR with clearly unverified public discovery data. Do not bypass challenges.
8. Deliver a local GitHub-ready package; no remote account mutation or hosting deployment is included.
