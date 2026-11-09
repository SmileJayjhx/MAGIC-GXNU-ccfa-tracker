Read README.md, RESEARCH.md and docs/CURRENT_WORK.md before modifying this project.

This is a buildless Notion embed widget. Serve dist/ over HTTP. Run python3 -m unittest discover -s tests -v and node --test tests/*.test.mjs after changing timing/data behavior. Run python3 scripts/update_data.py to refresh public data.

Workshop tracking is disabled at user request. Journal sources cover all topics in the configured registry: CCF A plus the explicit PR institutional-A exception. Never relabel PR as official CCF A. Do not infer an exact time or timezone from a date-only deadline, turn general journal calls into special issues, or assume a journal special issue accepts authors outside its stated restrictions. Preserve source provenance and failure baselines.

Data updates occur in a GitHub Pages workflow. Local delivery does not imply external repository creation or publication. Do not commit secrets or full CFP bodies. Re-read current state and verify claims before changing docs.

The original 10 conferences must remain alongside the added journal special issues. The default preview/embed URL is ?embed=1, without kind=journal or conf=PR. Do not mistake a filtered preview for removal of conference coverage. Avoid UI copy announcing that countdowns update every second; let the running time show it.
