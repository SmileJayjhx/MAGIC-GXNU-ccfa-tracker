# Output Contract

Updated (UTC): 2026-11-07 08:07 UTC

Verified at (UTC): 2026-11-07 08:07 UTC

Status: Verified. Static publish directory dist/. data/deadlines.json keeps schema_version=1 with additive monitor / health.journal_sources fields. New event kind=journal uses conference as the journal ID for existing filters; venue_type=journal distinguishes it.

Journal fields: ccf_rank, institution_rank, rank_note, call_status (open/upcoming/closed/rolling/unknown), eligibility (open/restricted/unknown), eligibility_note, verification (publisher_page/publisher_index/discovery_only), source_url, first_seen_at, checked_at, index_checked_at, detail_pending, stale. These are source observations, not institutional acceptance decisions.

Milestones with precision=date have a source date and null deadline_utc/shanghai/source_timezone; they MUST NOT generate a precise countdown. Explicit timestamps preserve source_local/source_timezone and produce UTC/Shanghai.

monitor contains registry, source health, per-URL hashes/line_hashes, attempted/checked times, the latest 120 change records and queue counts. Full CFP bodies are not published. Hash state is recovered from the previous Pages JSON. Event IDs must be unique. Failure does not reset successful observation times or erase known records.
