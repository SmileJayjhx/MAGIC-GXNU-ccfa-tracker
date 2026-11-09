# Config Reference

Updated (UTC): 2026-11-09 04:13 UTC

Verified at (UTC): 2026-11-09 04:13 UTC

Status: Verified. config/sources.json retains the 10 conference selections and official adapters. workshops_enabled=false disables API requests and removes Workshop/proposal output. journal_monitor defines enabled, catalog_edition/catalog_url, journals, sources, known_calls and detail_batch_size=32. topic_filter=null; no research-topic filtering is applied.

Journal registry requires CCF A except PR with explicit_exception=true and institution_rank=A. Manual journal additions must use a registered journal. Adapters: ieee_cs, springer, jmlr, elsevier, sps, huiban (discovery-only). Current SPS entry is the first page, not all archive pagination.

URL: embed=1; conf=conference/journal names; kind=all|main|track|journal|competition|discoveries; theme=auto|light|dark; verify=1 diagnostics. Legacy Workshop code remains for a future explicit re-enable but is off by default.

Indexes checked on each six-hour job; max 32 detail URLs selected per run, so detail cadence may exceed six hours. Local browser JSON refresh every five minutes. Optional DDL_PROXY supports a running local HTTP proxy.

Default scope is all configured conferences plus journals. A conf parameter restricts the venue set; the UI now shows that scope and offers a reset to all conferences/journals.
