"""Build same-origin deadline JSON. Python 3.11+, standard library + curl only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from audit_sources import fetch, PageParser, ROOT
from timezones import milestone, to_utc
from journal_monitor import monitor as monitor_journals

FIELDS={"abstract_deadline":("abstract","摘要截止"),"deadline":("paper","全文截止"),"rebuttal_deadline":("rebuttal","回复截止"),"decision_deadline":("decision","结果通知")}
MONTHS={name.lower():i for i,names in enumerate([("Jan","January"),("Feb","February"),("Mar","March"),("Apr","April"),("May",),("Jun","June"),("Jul","July"),("Aug","August"),("Sep","September"),("Oct","October"),("Nov","November"),("Dec","December")],1) for name in names}
KINDS=re.compile(r"workshop|challenge|competition|special.track|dataset|benchmark|ai.for|applied.data|industry|short.paper|resource|demo|call.?for.?papers|\bcfp\b|special.issue|journal.track|征稿|专题",re.I)
IGNORE=re.compile(r"reviewer|guideline|committee|chair|sponsor|policy|privacy|contact|login|membership",re.I)


def iso_now(): return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def load(path,default=None):
    try: return json.loads(Path(path).read_text())
    except (OSError,ValueError): return default
def dump(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    os.replace(temp,path)


def normalize_catalog(catalog,config,checked):
    now=datetime.now(timezone.utc)
    events,conferences,errors=[],[],[]
    for selected in config["conferences"]:
        conf=next((c for c in catalog if c.get("title")==selected["catalog_title"]),None)
        if not conf:
            errors.append("Missing conference: "+selected["title"]);continue
        editions=sorted(conf.get("confs",[]),key=lambda e:e["year"],reverse=True)
        if not editions: continue
        latest=editions[0]
        conferences.append({"conference":selected["title"],"catalog_title":conf["title"],"ccf_rank":conf.get("rank",{}).get("ccf"),"url":latest["link"],"latest_year":latest["year"]})
        for edition in editions:
            future = False
            for point in edition.get("timeline", []):
                try:
                    absolute = to_utc(point.get("deadline"), edition.get("timezone"))
                    if absolute and datetime.fromisoformat(absolute.replace("Z", "+00:00")) > now:
                        future = True
                except (ValueError, TypeError):
                    pass
            if edition is not latest and not future: continue
            for index,point in enumerate(edition.get("timeline",[])):
                points=[]
                for field,(kind,label) in FIELDS.items():
                    if not point.get(field): continue
                    try: points.append(milestone(kind,label,point[field],edition["timezone"]))
                    except (ValueError,KeyError) as exc: errors.append(f"{edition.get('id')} {field}: {exc}")
                title="主会论文"
                comment=point.get("comment","")
                if len(edition.get("timeline",[]))>1:title+=f" · 第 {index+1} 轮"
                events.append({"id":f"ccf-{edition.get('id')}-{index}","conference":selected["title"],"year":edition["year"],"title":title,"kind":"main","ccf_rank":conf.get("rank",{}).get("ccf"),"milestones":points,"url":edition["link"],"source_url":config["catalog_url"],"source_type":"ccfddl","checked_at":checked,"note":comment,"tags":[]})
    return events,conferences,errors


def english_date(value):
    value=" ".join(value.replace("\u00a0"," ").split())
    value=re.sub(r"(\d)(st|nd|rd|th)\b",r"\1",value,flags=re.I)
    patterns=[r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b",r"\b([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})\b"]
    for i,pattern in enumerate(patterns):
        match=re.search(pattern,value)
        if not match: continue
        a,b,y=match.groups();d,m=(a,b) if i==0 else (b,a)
        month=MONTHS.get(m.lower())
        if month:
            return datetime(int(y),month,int(d)).date().isoformat()
    return None


def make_official(spec,identifier,title,kind,points,checked):
    return{"id":f"official-{spec['id']}-{identifier}","conference":spec["conference"],"year":spec["year"],"title":title,"kind":kind,"milestones":points,"url":spec["url"],"source_url":spec["url"],"source_type":"official","source_id":spec["id"],"checked_at":checked,"note":"","tags":[]}


def parse_official(spec,page):
    if not page["ok"]: return []
    if spec["adapter"]=="paiec":
        hit=re.search(r"Extended deadline:\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})\s+at\s+(\d{2}:\d{2})\s+Anywhere on Earth",page["text"],re.I)
        if not hit:return []
        date=english_date(hit.group(1))
        point=milestone("report","代码与技术报告截止",date+" "+hit.group(2)+":00","AoE",precision="minute",evidence=hit.group(0))
        event=make_official(spec,"report",spec["title"],"competition",[point],page["checked_at"])
        event["note"]="官网已延期；此节点为最终代码与技术报告提交。"
        return[event]
    if spec["adapter"]=="www_dates":
        # This page explicitly states 11:59 PM AoE. Section names keep unlike calls apart.
        if not re.search(r"11:59\s*PM",page["text"],re.I) or "AoE" not in page["text"]: return []
        definitions={"Short Papers":("short","Short Papers","track"),"Demo Papers":("demo","Demo Papers","track"),"Workshop Proposals & Papers":("workshops","Workshop 论文 · 官方统一日程","workshop"),"PhD Symposium":("phd","PhD Symposium","track"),"Resource Submissions":("resources","Resource Submissions","track"),"Industry Showcase":("showcase","Industry Showcase","track")}
        grouped={}
        for section,row in zip(page.get("row_sections",[]),page["rows"]):
            if section not in definitions or len(row)<2: continue
            label,value=row[0],row[1]
            if "Proposal" in label: continue
            if not re.search(r"submission",label,re.I): continue
            date=english_date(value)
            if not date: continue
            kind="abstract" if "Abstract" in label else "paper"
            label_cn="摘要截止" if kind=="abstract" else "投稿截止"
            grouped.setdefault(section,[]).append(milestone(kind,label_cn,date+" "+spec["clock"],spec["timezone"],precision=spec["precision"],evidence=f"{section}: {label} | {value}; 11:59 PM AoE"))
        return[make_official(spec,definitions[k][0],definitions[k][1],definitions[k][2],v,page["checked_at"]) for k,v in grouped.items()]
    if spec["adapter"]=="kdd_track":
        if not re.search(r"end.of.day",page["text"],re.I) or not re.search(r"AoE|Anywhere on Earth",page["text"],re.I):return []
        points=[]
        for label,kind,cn in[("Abstract Deadline","abstract","摘要截止"),("Paper Deadline","paper","全文截止")]:
            hit=re.search(re.escape(label)+r"\s*:?\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4})",page["text"],re.I)
            if hit:
                date=english_date(hit.group(1))
                if date:points.append(milestone(kind,cn,date+" "+spec["clock"],spec["timezone"],precision=spec["precision"],evidence=hit.group(0)))
        if points:return[make_official(spec,"track",spec["title"],spec["kind"],points,page["checked_at"])]
    return []


def normalize_workshops(payload,config,checked):
    selected={c["title"].lower():c["title"] for c in config["conferences"]}
    blocked=set(config.get("excluded_workshop_slugs",[]))
    result,errors=[],[]
    # Keep current/next editions. Past editions are accessible upstream.
    minimum_year=datetime.now(timezone.utc).year
    for item in payload.get("workshops",[]):
        if item.get("conference") not in selected or item.get("year",0)<minimum_year:continue
        if item.get("slug") in blocked or item.get("not_running"):continue
        points=[]
        invalid = False
        for field,utc_field,kind,label in[("abstract_deadline","abstract_deadline_utc","abstract","摘要截止"),("submission_deadline","deadline_utc","paper","论文投稿截止")]:
            raw,absolute=item.get(field),item.get(utc_field)
            if not absolute:continue
            try:
                p=milestone(kind,label,raw,item.get("timezone"),precision="minute")
                if not p["deadline_utc"] or abs((datetime.fromisoformat(p["deadline_utc"].replace("Z","+00:00"))-datetime.fromisoformat(absolute.replace("Z","+00:00"))).total_seconds())>1:
                    raise ValueError("wall time and published UTC disagree")
                points.append(p)
            except (ValueError,TypeError) as exc:
                invalid = True
                errors.append(item["slug"]+": "+str(exc))
        if invalid:
            continue
        title=item.get("short_name") or item["name"]
        if item.get("track_label") and item["track_label"] not in title:title+=" · "+item["track_label"]
        result.append({"id":"workshop-"+item["slug"],"conference":selected[item["conference"]],"year":item["year"],"title":title,"full_title":item["name"],"kind":"workshop","milestones":points,"url":item.get("website") or "https://aiworkshoptracker.com/workshop/"+item["slug"]+"/","source_url":config["workshop_url"],"source_type":"workshop_tracker","checked_at":checked,"upstream_generated_at":payload.get("generated_at"),"note":("上游记录有延期，见官网。" if item.get("deadline_change") else ""),"tags":item.get("topics",[])})
    return result,errors


def discovery_kind(title):
    if re.search(r"special.issue|special.section|专刊|期刊专题",title,re.I):return"journal"
    if re.search(r"competiti|challenge|cup",title,re.I):return"competition"
    if re.search(r"workshop",title,re.I):return"workshop"
    return"track"


def discover(page,conference,year):
    result=[]
    if not page["ok"]:return result
    for link in page["links"]:
        title,url=link["title"],link["url"]
        if not title or len(title)>200 or IGNORE.search(title):continue
        if not KINDS.search(title):continue
        years=re.findall(r"(?<!\d)(20\d{2})(?!\d)",url)
        if years and str(year) not in years:continue
        # Don't turn a navigation label pointing back to the homepage into a new activity.
        if url.rstrip("/")==page["final_url"].rstrip("/"):continue
        result.append({"id":"link-"+hashlib.sha256(url.encode()).hexdigest()[:16],"conference":conference,"year":year,"title":title,"kind":discovery_kind(title),"url":url,"found_on":page["url"],"checked_at":page["checked_at"],"status":"observed"})
    return result[:40]


def run(args):
    config=load(ROOT/"config/sources.json")
    site=Path(args.site_dir or (ROOT/"dist" if (ROOT/"dist").exists() else ROOT))
    previous=load(site/"data/deadlines.json",{})
    if args.previous_url:
        previous_page=fetch(args.previous_url)
        remote_previous=load(ROOT/previous_page["cache_file"]) if previous_page["ok"] else None
        if isinstance(remote_previous,dict) and remote_previous.get("schema_version")==1 and isinstance(remote_previous.get("events"),list):previous=remote_previous
    errors=[]; checked=iso_now()
    if args.catalog_file:
        catalog=load(args.catalog_file)
        catalog_ok=bool(catalog)
    else:
        catalog_page=fetch(config["catalog_url"])
        catalog=load(ROOT/catalog_page["cache_file"]) if catalog_page["ok"] else None
        catalog_ok=bool(catalog)
    if catalog_ok:
        main,conferences,normalization_errors=normalize_catalog(catalog,config,checked)
        errors.extend(normalization_errors)
        if len(conferences)!=len(config["conferences"]):raise RuntimeError("Catalog missing selected conferences; refusing incomplete replacement")
    elif previous.get("events"):
        main=[{**e,"stale":True} for e in previous["events"] if e["source_type"]=="ccfddl" and not e["id"].startswith("awaiting-")]
        conferences=previous["conferences"];errors.append("CCFDDL fetch failed; retained previous records")
    else:raise RuntimeError("Cannot load catalog and no previous data is available")
    if args.workshop_file:
        workshop_payload=load(args.workshop_file)
    elif not config.get("workshops_enabled", True):
        workshop_payload = None
    elif args.offline_audit:
        workshop_payload=None
    else:
        workshop_page=fetch(config["workshop_url"])
        workshop_payload=load(ROOT/workshop_page["cache_file"]) if workshop_page["ok"] else None
    workshop_enabled=config.get("workshops_enabled",True)
    workshop_ok=bool(workshop_payload and isinstance(workshop_payload.get("workshops"),list)) if workshop_enabled else None
    if workshop_ok:
        workshops,workshop_errors=normalize_workshops(workshop_payload,config,checked);errors.extend(workshop_errors)
    elif workshop_enabled:
        workshops=[{**e,"stale":True} for e in previous.get("events",[]) if e["source_type"]=="workshop_tracker"]
        errors.append("Workshop upstream unavailable; retained previous records")
    else:
        workshops=[]
    url_meta={c["url"]:(c["conference"],c["latest_year"]) for c in conferences}
    for source in config["extra_discovery_sources"]+config["official_sources"]:url_meta[source["url"]]=(source["conference"],source["year"])
    pages={}
    if args.offline_audit:
        for file in args.offline_audit:
            for page in load(file,[]):
                if page.get("ok"):pages[page["url"]]=page
        # Reparse saved HTML to pick up parser section support; don't relabel old snapshots as fresh.
        for page in pages.values():
            file=ROOT/page["cache_file"]
            if file.exists():
                p=PageParser();p.feed(file.read_text(errors="replace"));page.update(rows=p.rows,row_sections=p.row_sections,text=p.text,links=page["links"])
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for page in pool.map(fetch,url_meta):pages[page["url"]]=page
    official=[]; health=[]
    for source in config["official_sources"]:
        page=pages.get(source["url"],{"ok":False})
        parsed=parse_official(source,page)
        if parsed:official.extend(parsed)
        else:
            old=[{**e,"stale":True} for e in previous.get("events",[]) if e.get("source_id")==source["id"]]
            official.extend(old)
            errors.append(source["id"]+": "+("page format needs review" if page["ok"] else "fetch failed"))
        health.append({"source_id":source["id"],"url":source["url"],"ok":bool(parsed),"http_status":page.get("http_status"),"checked_at":page.get("checked_at"),"sha256":page.get("sha256"),"event_count":len(parsed)})
    discoveries=[]
    for url,meta in url_meta.items():
        page=pages.get(url,{"ok":False})
        discoveries.extend(discover(page,*meta))
    if not workshop_enabled:
        official=[e for e in official if e["kind"] not in {"workshop","proposal"}]
        discoveries=[d for d in discoveries if d["kind"] not in {"workshop","proposal"}]
    # Merge last known links when their source is unavailable.
    current={d["id"]:d for d in discoveries}
    for d in previous.get("discoveries",[]):
        if not workshop_enabled and d["kind"] in {"workshop","proposal"}:continue
        if d["found_on"] not in pages or not pages[d["found_on"]]["ok"]:current.setdefault(d["id"],d)
    old_ids={d["id"] for d in previous.get("discoveries",[])}
    for d in current.values():
        if d["id"] not in old_ids and previous:d["status"]="new"
    manual=[]
    for event in load(ROOT/"config/extra-events.json",[]):
        if event.get("kind")=="journal":
            registry={j["id"]:j for j in config.get("journal_monitor",{}).get("journals",[])}
            if event.get("conference") not in registry:raise ValueError("Manual journal must be in the verified journal registry")
            journal=registry[event["conference"]]
            event={**event,"ccf_rank":journal["ccf_rank"],"institution_rank":journal.get("institution_rank"),"rank_note":journal.get("rank_note"),"venue_type":"journal"}
        points=[milestone(p["kind"],p["label"],p["local"],p["timezone"],precision=p.get("precision","second")) for p in event["milestones"]]
        manual.append({**event,"id":"manual-"+event["id"],"milestones":points,"source_type":"official","source_url":event["url"],"checked_at":event.get("verified_at"),"note":event.get("note","")})
    # Offline fixtures must not cause live journal network requests.
    if args.offline_audit and config.get("journal_monitor",{}).get("enabled"):
        journal_fetch=lambda url:pages.get(url,{"url":url,"ok":False})
    else:journal_fetch=fetch
    journals,monitor_state,journal_errors=monitor_journals(config,pages,{**previous,"conferences":conferences},checked,journal_fetch)
    errors.extend(journal_errors)
    events=main+official+workshops+manual+journals
    if not workshop_enabled:events=[e for e in events if e["kind"] not in {"workshop","proposal"}]
    # Missing future editions stay visible without guessing a year or a date.
    now=datetime.now(timezone.utc)
    for c in conferences:
        mains=[e for e in main if e["conference"]==c["conference"]]
        future=any(p.get("deadline_utc") and datetime.fromisoformat(p["deadline_utc"].replace("Z","+00:00"))>now for e in mains for p in e["milestones"] if p["kind"] in {"abstract","paper"})
        unknown=any(not p.get("deadline_utc") for e in mains for p in e["milestones"] if p["kind"]=="paper")
        if not future and not unknown:
            events.append({"id":"awaiting-"+c["conference"],"conference":c["conference"],"year":None,"title":"后续投稿日期待收录","kind":"main","ccf_rank":c["ccf_rank"],"milestones":[],"url":c["url"],"source_url":config["catalog_url"],"source_type":"ccfddl","checked_at":checked if catalog_ok else previous.get("catalog_checked_at"),"note":"当前数据只有最近已收录届次，可从官网查看新消息。"})
    old={e["id"]:e for e in previous.get("events",[])}
    for e in events:
        if e["id"] in old:
            old_points=[(m.get("kind"),m.get("deadline_utc")) for m in old[e["id"]].get("milestones",[])]
            new_points = [(m.get("kind"), m.get("deadline_utc")) for m in e["milestones"]]
            if old_points != new_points:
                e["updated_at"] = checked
    if len({e["id"] for e in events}) != len(events):
        raise RuntimeError("Duplicate event IDs; refusing to replace published data")
    journal_failures=sum(not s["ok"] for s in monitor_state.get("sources",[]))
    output={"schema_version":1,"generated_at":checked,"catalog_checked_at":checked if catalog_ok else previous.get("catalog_checked_at"),"workshop_checked_at":checked if workshop_ok else previous.get("workshop_checked_at"),"workshop_generated_at":workshop_payload.get("generated_at") if workshop_ok else previous.get("workshop_generated_at"),"display_timezone":"Asia/Shanghai","conferences":conferences,"events":events,"discoveries":list(current.values()),"monitor":monitor_state,"health":{"catalog_ok":catalog_ok,"workshops_enabled":workshop_enabled,"workshop_ok":workshop_ok,"failed_sources":sum(not s["ok"] for s in health)+int(not catalog_ok)+int(workshop_enabled and not workshop_ok)+journal_failures+monitor_state.get("detail_failures",0),"official_sources":health,"journal_sources":monitor_state.get("sources",[]),"warnings":errors}}
    dump(site/"data/deadlines.json",output)
    evidence={"ran_at":checked,"catalog_ok":catalog_ok,"workshop_ok":workshop_ok,"workshops_enabled":workshop_enabled,"catalog_conferences":len(catalog) if catalog else None,"selected_conferences":len(conferences),"main_events":len(main),"official_events":len(official),"workshop_events":len(workshops),"journal_events":len(journals),"discovery_links":len(current),"official_sources":health,"journal_sources":monitor_state.get("sources",[]),"details_checked":monitor_state.get("details_checked",0),"details_pending":monitor_state.get("details_pending",0),"warnings":errors,"offline":bool(args.offline_audit)}
    dump(ROOT/"evidence/latest-run.json",evidence)
    print(json.dumps(evidence,ensure_ascii=False))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--site-dir");p.add_argument("--catalog-file");p.add_argument("--workshop-file");p.add_argument("--offline-audit",action="append");p.add_argument("--previous-url")
    run(p.parse_args())
