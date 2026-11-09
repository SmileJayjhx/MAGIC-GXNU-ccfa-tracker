import json
from pathlib import Path
from audit_sources import audit, ROOT

URLS = [
 "https://icml.cc/Conferences/2027/Dates",
 "https://icml.cc/Conferences/2027/CallForPositionPapers",
 "https://iclr.cc/Conferences/2027/Dates",
 "https://www2027.thewebconf.org/important-dates/",
 "https://kdd2027.kdd.org/datasets-and-benchmarks-track-call-for-papers/",
 "https://kdd2027.kdd.org/ai4sciences-track-call-for-papers/",
 "https://aaai.org/conference/aaai/aaai-27/aia-call/",
 "https://aaai.org/conference/aaai/aaai-27/aisi-call/",
 "https://sigir2027.org/pages/submit-tracks.html",
 "https://cvpr.thecvf.com/Conferences/2027/Dates",
 "https://neurips.cc/virtual/2026/events/competition",
 "https://ieeebibm.org/BIBM2026/",
]
items = audit(URLS)
(ROOT / "evidence" / "details-audit.json").write_text(json.dumps(items, ensure_ascii=False, indent=2))
for x in items:
 print(json.dumps({"url":x["url"],"ok":x["ok"],"rows":x["rows"][:35],"text":x["text"][-9500:] if not x["rows"] else x["text"][-1300:]},ensure_ascii=False))
