"""Publisher CFP discovery and persistent text-change monitoring, without topic filters."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import ipaddress
import re
from urllib.parse import urlsplit, urlunsplit

from timezones import milestone

SPECIAL = re.compile(r"special\s+(?:issue|section|topic)|专题|专刊", re.I)
DEADLINE = re.compile(r"submission\s+(?:deadline|date)|manuscript.{0,25}(?:due|deadline)|papers?.{0,20}(?:due|deadline)|submissions?\s+due|截止", re.I)
MONTHS = {name.lower(): i for i, names in enumerate([
    ("Jan", "January"), ("Feb", "February"), ("Mar", "March"), ("Apr", "April"),
    ("May",), ("Jun", "June"), ("Jul", "July"), ("Aug", "August"),
    ("Sep", "Sept", "September"), ("Oct", "October"), ("Nov", "November"), ("Dec", "December")], 1) for name in names}
DATE = re.compile(r"\b(?:20\d\d-\d{2}-\d{2}|\d{1,2}[\s-]+[A-Za-z]+[\s-]+20\d\d|[A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?,?\s+20\d\d)\b", re.I)
ZONE = re.compile(r"\b(?:AoE|Anywhere\s+on\s+Earth|UTC\s*[+−-]\s*\d{1,2}(?::\d{2})?|GMT\s*[+−-]\s*\d{1,2}(?::\d{2})?|UTC|GMT|PST|PDT|PT|EST|EDT)\b", re.I)
TIME = re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?(?![A-Za-z])", re.I)
BLOCKED = re.compile(r"page not found|are you a robot|captcha challenge|access denied|enable javascript and cookies", re.I)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def public_url(value):
    """Only follow ordinary public web links; keep query strings, strip fragments."""
    try:
        u = urlsplit(value)
        if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password:
            return None
        if u.hostname.lower() == "localhost" or u.hostname.lower().endswith((".local", ".localhost")):
            return None
        try:
            if not ipaddress.ip_address(u.hostname).is_global:
                return None
        except ValueError:
            pass
        if re.search(r"\.(?:pdf|zip|png|jpg|jpeg|svg|ics|xml)$", u.path, re.I):
            return None
        return urlunsplit((u.scheme, u.netloc.lower(), u.path or "/", u.query, ""))
    except (TypeError, ValueError):
        return None


def usable(page):
    return bool(page.get("ok") and len(page.get("text", "")) > 40 and not BLOCKED.search(page.get("page_title", "") + " " + page.get("text", "")[:500]))


def date_value(raw):
    value = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", raw, flags=re.I)
    if re.fullmatch(r"20\d\d-\d{2}-\d{2}", value):
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    parts = value.replace(",", "").replace("-", " ").split()
    day, month, year = (parts[0], parts[1], parts[2]) if parts[0].isdigit() else (parts[1], parts[0], parts[2])
    return datetime(int(year), MONTHS[month.lower()], int(day)).date().isoformat()


def deadlines(text):
    """Date-only deadlines stay date-only. Never assume midnight, AoE, or a local zone."""
    lines = text.splitlines()
    result, seen = [], set()
    for i, line in enumerate(lines):
        if not DEADLINE.search(line) or re.search(r"revision|revised|camera.ready|final manuscript|proposal", line, re.I):
            continue
        context = line if DATE.search(line) else line + " " + (lines[i+1] if i+1 < len(lines) else "")
        dates = list(DATE.finditer(context))
        # Multiple dates often mean an old/new deadline or unrelated dates. Require review.
        if len(dates) != 1:
            continue
        try:
            date = date_value(dates[0].group())
        except (ValueError, KeyError, IndexError):
            continue
        if date in seen:
            continue
        seen.add(date)
        point = {"kind": "paper", "label": "期刊专题投稿截止", "source_local": date,
                 "source_timezone": None, "deadline_utc": None, "shanghai": None,
                 "precision": "date", "evidence": context[:650], "date": date}
        # A timestamp must be explicitly stated next to this date, not elsewhere on the page.
        zone = ZONE.search(context)
        zones = list(ZONE.finditer(context))
        clock = next((c for c in TIME.finditer(context) if not any(z.start() <= c.start() < z.end() for z in zones)), None)
        if clock and zone:
            hour, minute, second = int(clock[1]), int(clock[2]), int(clock[3] or 0)
            if clock[4]:
                if not 1 <= hour <= 12:
                    result.append(point)
                    continue
                hour = hour % 12 + (12 if clock[4].replace(".","").upper() == "PM" else 0)
            tz = zone.group().replace("−", "-")
            tz = re.sub(r"\s+", "", tz)
            if tz.lower() == "anywhereonearth":
                tz = "AoE"
            if tz.upper().startswith("GMT"):
                tz = "UTC" + tz[3:]
            try:
                precise = milestone("paper", point["label"], f"{date} {hour:02}:{minute:02}:{second:02}", tz,
                                    precision="second" if clock[3] else "minute", evidence=context[:650])
                point.update(precise)
            except (ValueError, TypeError):
                pass
        result.append(point)
    return result[:8]


def eligibility(text):
    restricted = re.search(r"[^\n.]{0,100}(?:by invitation only|invitation.only|only invited|only.{0,40}selected papers|extended versions of selected)[^\n.]{0,200}", text, re.I)
    if restricted:
        return "restricted", restricted.group().strip()
    opened = re.search(r"[^\n.]{0,80}(?:open call for papers|open to all|open submissions)[^\n.]{0,160}", text, re.I)
    return ("open", opened.group().strip()) if opened else ("unknown", "未自动确认是否有邀请或论文扩展限制，请核对征稿原文。")


def section_text(page, title, all_titles):
    text = page.get("content_text") or page.get("text", "")
    start = text.find(title)
    if start < 0:
        return ""
    ends = [text.find(t, start+len(title)) for t in all_titles if t != title]
    ends = [x for x in ends if x >= 0]
    return text[start:min(ends) if ends else start+6000]


def index_items(source, page):
    if not usable(page):
        return []
    items = []
    if source["adapter"] == "huiban":
        # Discovery fallback only: retain titles/dates and links, not full CFP bodies.
        for article in page.get("articles", []):
            lines = article["text"].splitlines()
            if not lines or not SPECIAL.search(lines[0]):
                continue
            links = [x["url"] for x in page.get("links", []) if x.get("article_id") == article["id"] and urlsplit(x["url"]).hostname == "www.sciencedirect.com" and "/special-issue/" in x["url"]]
            url = links[0] if links else source["url"]+"#"+article["id"]
            items.append({"journal":source["journal"],"title":lines[0],"url":url,"source_id":source["id"],"source_url":source["url"],"index_text":"\n".join(lines[:2]),"discovery_only":True})
        return items
    for link in page.get("links", []):
        url, title = public_url(link["url"]), link.get("title", "").strip()
        if not url or not title:
            continue
        matched = False
        if source["adapter"] == "ieee_cs":
            matched = urlsplit(url).hostname in {"www.computer.org", "computer.org"} and f"/digital-library/journals/{source['code']}/" in url and bool(SPECIAL.search(title))
        elif source["adapter"] == "springer":
            matched = urlsplit(url).hostname in {"link.springer.com", "link.springernature.com"} and "/collections/" in url
        elif source["adapter"] == "jmlr":
            matched = urlsplit(url).hostname in {"www.jmlr.org", "jmlr.org"} and "/special_issues/" in url and link.get("section", "").strip() == "Active"
        elif source["adapter"] == "elsevier":
            matched = urlsplit(url).hostname in {"www.sciencedirect.com", "www.journals.elsevier.com"} and ("/special-issue/" in url or "/about/call-for-papers/" in url)
        elif source["adapter"] == "sps":
            matched = bool(re.search(r"\b"+re.escape(source["journal"])+r"\b", title, re.I) and SPECIAL.search(title))
        if matched:
            items.append({"journal": source["journal"], "title": title, "url": url, "source_id": source["id"],
                          "source_url": source["url"], "index_status":"open" if source["adapter"]=="jmlr" else None})
    titles = [x["title"] for x in items]
    for item in items:
        item["index_text"] = section_text(page, item["title"], titles)
    return items


def observe_page(page, old, checked, title, venue, role):
    """Keep compact public-text baselines in the published JSON for the next Actions run."""
    if not usable(page):
        return ({**old, "url": page.get("url", old.get("url")), "title": title, "venue": venue,
                 "role": role, "ok": False, "attempted_at": checked, "http_status": page.get("http_status")}, None)
    text = page.get("content_text") or page.get("text", "")
    lines = [" ".join(x.split()) for x in text.splitlines() if x.strip()]
    content = "\n".join(lines)
    signature = digest(content)
    observation = {"url": page["url"], "title": title, "venue": venue, "role": role, "ok": True,
                   "checked_at": page.get("checked_at", checked), "attempted_at": checked,
                   "http_status": page.get("http_status"), "hash": signature,
                   "line_hashes": [digest(x) for x in lines]}
    change = None
    if old.get("hash") and old["hash"] != signature:
        before = set(old.get("line_hashes", [digest(x) for x in old.get("body", "").splitlines()]))
        added = [x for x in lines if digest(x) not in before]
        useful = [x for x in added if DEADLINE.search(x) or SPECIAL.search(x) or re.search(r"call for|extended|postponed|open for|submission status", x, re.I)]
        change = {"id": "change-"+digest(page["url"]+signature), "url": page["url"], "title": title,
                  "conference": venue, "changed_at": checked, "kind": "page_changed", "role": role,
                  "summary": ("；".join(useful[:2]) or "正文有变化，请查看官网确认。")[:300]}
    return observation, change


def monitor(config, pages, previous, checked, fetcher):
    cfg = config.get("journal_monitor", {})
    if not cfg.get("enabled"):
        return [], {}, []
    registry = {j["id"]: j for j in cfg["journals"]}
    for j in registry.values():
        if j["ccf_rank"] != "A" and not (j["id"] == "PR" and j.get("institution_rank") == "A" and j.get("explicit_exception")):
            raise ValueError("Journal is outside CCF A / explicit PR exception: "+j["id"])
    sources = cfg["sources"]
    missing = list(dict.fromkeys(s["url"] for s in sources if s["url"] not in pages))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for page in pool.map(fetcher, missing):
            pages[page["url"]] = page
    old_monitor = previous.get("monitor", {})
    old_pages = old_monitor.get("pages", {})
    observed, changes = {}, list(old_monitor.get("changes", []))
    health, current = [], {}
    old_events = {e["id"]: e for e in previous.get("events", []) if e.get("kind") == "journal" and e.get("conference") in registry}
    for source in sources:
        if source["journal"] not in registry:
            raise ValueError("Unknown journal: "+source["journal"])
        page = pages.get(source["url"], {"url": source["url"], "ok": False})
        old = old_pages.get(source["url"], {})
        observation, change = observe_page(page, old, checked, "出版社征稿索引", "期刊", "index")
        observed[source["url"]] = observation
        if change:
            changes.append(change)
        found = index_items(source, page)
        health.append({"source_id": source["id"], "journal": source["journal"], "url": source["url"],
                       "ok": usable(page), "http_status": page.get("http_status"), "checked_at": page.get("checked_at"), "discovered": len(found)})
        for item in found:
            identifier = "journal-"+digest(item["journal"]+item["url"])
            if identifier in current and item.get("discovery_only") and not current[identifier].get("discovery_only"):
                continue
            current[identifier] = {**old_events.get(identifier, {}), **item, "id": identifier, "listed": True}
            if old_monitor and identifier not in old_events:
                changes.append({"id":"new-"+identifier,"url":item["url"],"title":item["title"],"conference":item["journal"],"changed_at":checked,"kind":"new_call","role":"call","summary":"征稿索引中新发现的专题，尚需核对投稿条件。"})
    # Still revisit known calls if an index is temporarily unavailable or drops an entry.
    for identifier, item in old_events.items():
        if identifier not in current:
            current[identifier] = {**item, "listed": False, "index_text": ""}
    for item in cfg.get("known_calls", []):
        if item["journal"] not in registry or not public_url(item["url"]):
            raise ValueError("Invalid configured journal call")
        identifier = "journal-"+digest(item["journal"]+item["url"])
        current.setdefault(identifier, {**old_events.get(identifier, {}), **item, "id": identifier, "listed": False, "index_text": ""})
    # Least recently attempted first; the queue survives between deployments.
    queue = sorted(current.values(), key=lambda x: (bool(re.search(r"Submission status\s+Closed",x.get("index_text", ""),re.I)), old_pages.get(x["url"], {}).get("attempted_at", ""), x["id"]))
    fetchable = [x for x in queue if urlsplit(x["url"]).hostname not in {"www.myhuiban.com","myhuiban.com"}]
    selected = fetchable[:cfg.get("detail_batch_size", 32)]
    todo = list(dict.fromkeys(x["url"] for x in selected if x["url"] not in pages))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for page in pool.map(fetcher, todo):
            pages[page["url"]] = page
    selected_urls = {x["url"] for x in selected}
    events = []
    for item in current.values():
        journal = registry[item["journal"]]
        old = old_events.get(item["id"], {})
        page = pages.get(item["url"])
        index_body = item.pop("index_text", "")
        body = index_body
        detail_ok = bool(page and usable(page))
        if page and item["url"] in selected_urls:
            observed[item["url"]], change = observe_page(page, old_pages.get(item["url"], {}), checked, item["title"], item["journal"], "call")
            if change:
                changes.append(change)
            if detail_ok:
                body = page.get("content_text") or page.get("text", "")
        elif item["url"] in old_pages:
            observed[item["url"]] = old_pages[item["url"]]
        # A fresh publisher index must still update a changed date/status even if detail is queued.
        points = deadlines(body) if body else old.get("milestones", [])
        if not points and index_body:
            points = deadlines(index_body)
        if not detail_ok:
            for p in points:
                previous_precise=next((m for m in old.get("milestones",[]) if m.get("deadline_utc") and m.get("source_local", "").startswith(p.get("date", "NO_DATE"))),None)
                if previous_precise and not p.get("deadline_utc"):
                    p.update(previous_precise)
        # Publisher collection indexes sometimes express an opening/closing date range.
        if not points and re.search(r"Open for submission", index_body or body, re.I):
            hit = re.search(r"Open for submission\s+(.*)",index_body or body,re.I)
            matches = list(DATE.finditer(hit[1])) if hit else []
            if len(matches) == 2:
                points = deadlines("Submission deadline: "+matches[-1].group())
        state = "unknown"
        hit = re.search(r"Submission status\s+(Open|Closed|Upcoming)", body, re.I) or re.search(r"Submission status\s+(Open|Closed|Upcoming)", index_body, re.I)
        if hit:
            state = hit[1].lower()
        elif re.search(r"^CLOSED\b", item["title"], re.I) or re.search(r"\bsubmissions? (?:are |is )?closed\b|no longer accepting", body, re.I):
            state = "closed"
        elif re.search(r"rolling basis|rolling submissions", body, re.I):
            state = "rolling"
        if state == "unknown":
            state = item.get("index_status") or old.get("call_status", "unknown")
        access, access_note = eligibility(body)
        if not body or (not detail_ok and access == "unknown" and old.get("eligibility")):
            access, access_note = old.get("eligibility", "unknown"), old.get("eligibility_note", access_note)
        note = ""
        if not any(p.get("deadline_utc") for p in points) and points:
            note = "官网仅给日期，截止时刻或时区尚未明确。"
        if item.get("discovery_only") and not detail_ok:
            note = "汇总页给出的征稿线索，尚未核对出版社原文。"
        if not points:
            note = "未提取到明确的投稿截止日，请查看征稿原文。" if state != "rolling" else "官网说明滚动投稿，未设置固定截止倒计时。"
        event = {**item, "conference": item["journal"], "venue_type": "journal", "year": None,
                 "kind": "journal", "ccf_rank": journal["ccf_rank"], "institution_rank": journal.get("institution_rank"),
                 "rank_source": cfg["catalog_url"], "rank_note": journal.get("rank_note", ""),
                 "source_type": "cfp_discovery" if item.get("discovery_only") and not detail_ok else "publisher", "milestones": points, "call_status": state,
                 "eligibility": access, "eligibility_note": access_note, "note": note,
                 "first_seen_at": old.get("first_seen_at", checked),
                 "checked_at": page.get("checked_at", checked) if detail_ok else old.get("checked_at"),
                 "index_checked_at": checked if item.get("listed") else old.get("index_checked_at"),
                 "stale": bool(page and not detail_ok), "detail_pending": item["url"] not in selected_urls and not old.get("checked_at"),
                 "tags": [], "verification": "publisher_page" if detail_ok else "discovery_only" if item.get("discovery_only") else "publisher_index"}
        if old and (old.get("milestones") != points or old.get("call_status") != state):
            event["updated_at"] = checked
        events.append(event)
    # Baseline conference pages as well; same-URL CFP edits are visible in the changes feed.
    conference_sources = [{"url":c["url"],"conference":c["conference"],"title":c["conference"]+" 官网"} for c in previous.get("conferences", [])]
    conference_sources += config.get("official_sources", []) + config.get("extra_discovery_sources", [])
    for conference in conference_sources:
        page = pages.get(conference["url"])
        if page:
            url = conference["url"]
            observed[url], change = observe_page(page, old_pages.get(url, {}), checked, conference.get("title",conference["conference"]+" 征稿页"), conference["conference"], "conference")
            if change:
                changes.append(change)
    by_id = {x["id"]: x for x in changes}
    changes = sorted(by_id.values(), key=lambda x: x["changed_at"], reverse=True)[:120]
    state = {"checked_at": checked, "scope": "all_topics", "journals": list(registry.values()), "sources": health,
             "pages": observed, "changes": changes, "details_checked": len(selected_urls),
             "details_pending": max(0, len(fetchable)-len(selected_urls)), "detail_failures": sum(not usable(pages.get(u, {})) for u in selected_urls)}
    return events, state, [s["journal"]+": journal index unavailable" for s in health if not s["ok"]]
