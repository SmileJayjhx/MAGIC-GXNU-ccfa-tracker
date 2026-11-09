"""Read public conference pages; save reproducible HTTP and link observations."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urljoin, urlsplit, urldefrag

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "work" / "cache"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.parts, self.rows, self.row_sections = [], [], [], []
        self.hidden = 0
        self.anchor = None
        self.row = None
        self.cell = None
        self.heading = None
        self.section = ""
        self.link_details, self.embedded_links, self.content_parts = [], [], []
        self.chrome_depth = 0
        self.list_depth = 0
        self.page_title = ""
        self.activity_title = ""
        self.blocks = []
        self.block = None
        self.articles, self.article = [], None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        if tag in {"nav", "header", "footer"}:
            self.chrome_depth += 1
        if tag in {"li", "tr"}:
            self.list_depth += 1
        if tag in {"iframe", "frame"} and attrs.get("src"):
            self.embedded_links.append(attrs["src"])
        if tag == "meta" and attrs.get("http-equiv", "").lower() == "refresh":
            match = re.search(r"url\s*=\s*['\"]?([^'\"]+)", attrs.get("content", ""), re.I)
            if match:
                self.embedded_links.append(match.group(1).strip())
        if tag == "a":
            self.anchor = [attrs.get("href", ""), [], {"section": self.section,
                "activity_title": self.activity_title,
                "article_id": self.article["id"] if self.article else "",
                "in_nav": bool(self.chrome_depth), "in_list": bool(self.list_depth)}]
        if tag == "h1":
            self.block = {"title": "", "anchor": attrs.get("id", ""), "parts": []}
            self.blocks.append(self.block)
        if tag == "article" and attrs.get("id", "").startswith("issue-"):
            self.article = {"id": attrs["id"], "parts": []}
            self.articles.append(self.article)
        if tag == "tr":
            self.row = []
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading = []
        if tag in {"td", "th"}:
            self.cell = []
        if tag in {"br", "p", "li", "tr", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "article":
            self.article = None
        if tag in {"script", "style", "noscript"}:
            self.hidden = max(0, self.hidden - 1)
        if tag == "a" and self.anchor:
            self.links.append((self.anchor[0], " ".join(self.anchor[1])))
            self.link_details.append({"href": self.anchor[0], "title": " ".join(self.anchor[1]), **self.anchor[2]})
            self.anchor = None
        if tag in {"td", "th"} and self.cell is not None:
            if self.row is not None:
                self.row.append(" ".join(self.cell))
            self.cell = None
        if tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
                self.row_sections.append(self.section)
            self.row = None
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and self.heading is not None:
            self.section = " ".join(self.heading)
            if tag == "h1":
                self.page_title = self.section
                self.activity_title = self.section
                if self.block is not None:
                    self.block["title"] = self.section
            self.heading = None
        if tag in {"p", "li", "tr", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")
            self.content_parts.append("\n")
            if self.block is not None:
                self.block["parts"].append("\n")
        if tag in {"nav", "header", "footer"}:
            self.chrome_depth = max(0, self.chrome_depth - 1)
        if tag in {"li", "tr"}:
            self.list_depth = max(0, self.list_depth - 1)

    def handle_data(self, data):
        if self.hidden:
            return
        if self.article is not None:
            self.article["parts"].append(data)
        value = " ".join(data.split())
        if value:
            self.parts.append(value + " ")
            if not self.chrome_depth:
                self.content_parts.append(value + " ")
                if self.block is not None:
                    self.block["parts"].append(value + " ")
            if self.anchor:
                self.anchor[1].append(value)
            if self.cell is not None:
                self.cell.append(value)
            if self.heading is not None:
                self.heading.append(value)

    @property
    def text(self):
        return "\n".join(" ".join(x.split()) for x in "".join(self.parts).splitlines() if x.strip())

    @property
    def content_text(self):
        return "\n".join(" ".join(x.split()) for x in "".join(self.content_parts).splitlines() if x.strip())


def fetch(url, *, cache=True):
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(url.encode()).hexdigest()[:18]
    body, headers = CACHE / (key + ".html"), CACHE / (key + ".headers")
    proxy_args = ["--proxy", os.environ["DDL_PROXY"]] if os.environ.get("DDL_PROXY") else []
    curl_command = [
        "curl", *proxy_args, "-sS", "-L", "--max-time", "25", "--retry", "1",
        "--proto", "=https,http", "--proto-redir", "=https,http",
        "-A", "AcademicDeadlineTracker/1.0 (public conference deadline checking)",
        "-D", str(headers), "-o", str(body), "-w", "%{http_code}\n%{url_effective}", url,
    ]
    if proxy_args:
        proc = subprocess.run(curl_command, capture_output=True, text=True)
    else:
        proc = subprocess.run(["node", str(ROOT / "scripts/fetch_page.mjs"), url, str(body), str(headers)], capture_output=True, text=True)
        if proc.returncode:
            proc = subprocess.run(curl_command, capture_output=True, text=True)
    lines = proc.stdout.strip().splitlines()
    code = int(lines[0]) if lines and lines[0].isdigit() else 0
    final_url = lines[-1] if len(lines) > 1 else url
    raw = body.read_bytes() if body.exists() else b""
    html = raw.decode("utf-8", errors="replace")
    parsed = PageParser()
    parsed.feed(html)
    allowed_headers = {"content-type", "access-control-allow-origin", "x-frame-options", "content-security-policy", "last-modified", "cache-control"}
    clean_headers = {}
    if headers.exists():
        for line in headers.read_text(errors="replace").splitlines():
            if ":" in line:
                name, value = line.split(":", 1)
                if name.lower() in allowed_headers:
                    clean_headers[name.lower()] = value.strip()
    observed = datetime.now(timezone.utc).isoformat(timespec="seconds")
    links, seen = [], set()
    for detail in parsed.link_details:
        href, label = detail["href"], detail["title"]
        absolute = urldefrag(urljoin(final_url, href))[0]
        if urlsplit(absolute).scheme not in {"http", "https"} or absolute in seen:
            continue
        seen.add(absolute)
        links.append({**{k:v for k,v in detail.items() if k != "href"}, "url": absolute, "title": label})
    return {"url": url, "final_url": final_url, "http_status": code,
            "ok": proc.returncode == 0 and 200 <= code < 300,
            "checked_at": observed, "headers": clean_headers,
            "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "error": proc.stderr.strip()[:300] if proc.returncode else None,
            "links": links, "text": parsed.text, "rows": parsed.rows, "row_sections": parsed.row_sections,
            "content_text": parsed.content_text, "page_title": parsed.page_title,
            "embedded_links": [urljoin(final_url, x) for x in parsed.embedded_links],
            "blocks": [{"title": b["title"], "anchor": b["anchor"], "text": "\n".join(" ".join(x.split()) for x in "".join(b["parts"]).splitlines() if x.strip())} for b in parsed.blocks],
            "articles": [{"id": a["id"], "text": "\n".join(" ".join(x.split()) for x in "".join(a["parts"]).splitlines() if x.strip())} for a in parsed.articles],
            "cache_file": str(body.relative_to(ROOT))}


def audit(urls):
    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(fetch, urls))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog-file")
    arguments = parser.parse_args()
    if arguments.catalog_file:
        data = json.loads(Path(arguments.catalog_file).read_text())
    else:
        source = json.loads((ROOT / "config/sources.json").read_text())["catalog_url"]
        response = fetch(source)
        if not response["ok"]:
            raise SystemExit("Catalog could not be fetched; pass --catalog-file with a saved JSON snapshot")
        data = json.loads((ROOT / response["cache_file"]).read_text())
    wanted = {"ICML", "ICLR", "NeurIPS", "SIGKDD", "AAAI", "WWW", "CVPR", "SIGIR", "ICDM", "BIBM"}
    urls = [max(c["confs"], key=lambda e: e["year"])["link"] for c in data if c["title"] in wanted]
    results = audit(urls)
    (ROOT / "evidence" / "homepage-audit.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    for item in results:
        related = [x for x in item["links"] if re.search(r"workshop|challenge|competiti|track|call.for|dates|important", x["title"] + " " + x["url"], re.I)]
        print(json.dumps({"url": item["url"], "status": item["http_status"], "ok": item["ok"], "links": related[:25]}, ensure_ascii=False))
