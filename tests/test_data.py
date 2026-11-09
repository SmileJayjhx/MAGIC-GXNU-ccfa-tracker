import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_sources import PageParser
from update_data import parse_official,normalize_catalog,normalize_workshops,english_date
import update_data

class DataTests(unittest.TestCase):
    def test_disabled_workshops_never_fetch_the_api(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);(root/"config").mkdir();(root/"dist/data").mkdir(parents=True)
            config={"catalog_url":"https://example.org/catalog","workshop_url":"https://example.org/workshops","workshops_enabled":False,"conferences":[{"title":"ICML","catalog_title":"ICML"}],"official_sources":[],"extra_discovery_sources":[]}
            catalog=[{"title":"ICML","rank":{"ccf":"A"},"confs":[{"id":"icml99","year":2099,"link":"https://example.org/conf","timezone":"AoE","timeline":[{"deadline":"2099-01-01 23:59:59"}]}]}]
            (root/"config/sources.json").write_text(json.dumps(config));(root/"config/extra-events.json").write_text("[]")
            saved=root/"catalog.json";saved.write_text(json.dumps(catalog))
            args=SimpleNamespace(site_dir=None,previous_url=None,catalog_file=str(saved),workshop_file=None,offline_audit=None)
            requested=[]
            def fetch(url):requested.append(url);return {"url":url,"ok":False}
            with patch.object(update_data,"ROOT",root),patch.object(update_data,"fetch",side_effect=fetch),redirect_stdout(StringIO()):update_data.run(args)
            result=json.loads((root/"dist/data/deadlines.json").read_text())
            self.assertNotIn(config["workshop_url"],requested)
            self.assertFalse(result["health"]["workshops_enabled"])
            self.assertFalse(any(e["kind"]=="workshop" for e in result["events"]))

    def test_english_date_variants(self):
        self.assertEqual(english_date("09 November 2026"),"2026-11-09")
        self.assertEqual(english_date("July 19, 2026"),"2026-07-19")

    def test_workshop_proposals_are_not_paper_deadlines(self):
        html='<h3>Workshop Proposals &amp; Papers</h3><p>11:59 PM AoE</p><table><tr><td>Proposal Submission</td><td>28 September 2026</td></tr><tr><td>Accepted Workshop Paper Submission</td><td>04 January 2027</td></tr></table>'
        p=PageParser();p.feed(html)
        spec={"id":"test","conference":"WWW","year":2027,"url":"https://example.org","adapter":"www_dates","clock":"23:59:00","timezone":"AoE","precision":"minute"}
        events=parse_official(spec,{"ok":True,"text":p.text,"rows":p.rows,"row_sections":p.row_sections,"checked_at":"2026-11-06T00:00:00Z"})
        self.assertEqual(len(events),1)
        self.assertEqual(len(events[0]["milestones"]),1)
        self.assertEqual(events[0]["milestones"][0]["shanghai"],"2027-01-05T19:59:00+08:00")

    def test_official_parser_refuses_missing_timezone_statement(self):
        spec={"adapter":"www_dates"}
        self.assertEqual(parse_official(spec,{"ok":True,"text":"Submission 1 January 2027"}),[])

    def test_workshop_already_utc_is_not_shifted_twice(self):
        payload={"workshops":[{"slug":"x","name":"Workshop","conference":"icml","year":2099,"website":"https://example.org","submission_deadline":"2099-01-01 11:59","timezone":"UTC","deadline_utc":"2099-01-01T11:59:00.000Z"}]}
        events,errors=normalize_workshops(payload,{"conferences":[{"title":"ICML"}],"workshop_url":"https://example.org/data"},"2026-11-06T00:00:00Z")
        self.assertEqual(errors,[])
        self.assertEqual(events[0]["milestones"][0]["shanghai"],"2099-01-01T19:59:00+08:00")

    def test_workshop_inconsistent_utc_is_not_counted(self):
        payload={"workshops":[{"slug":"x","name":"Workshop","conference":"icml","year":2099,"submission_deadline":"2099-01-01 11:59","timezone":"UTC","deadline_utc":"2099-01-01T12:59:00Z"}]}
        events,errors=normalize_workshops(payload,{"conferences":[{"title":"ICML"}],"workshop_url":"https://example.org/data"},"2026-11-06T00:00:00Z")
        self.assertEqual(events,[])
        self.assertEqual(len(errors),1)

    def test_kdd_alias_and_multiple_rounds(self):
        catalog=[{"title":"SIGKDD","rank":{"ccf":"A"},"confs":[{"id":"kdd99","year":2099,"link":"https://example.org","timezone":"AoE","timeline":[{"deadline":"2098-07-26 23:59:59"},{"deadline":"2099-02-01 23:59:59"}]}]}]
        events,conferences,errors=normalize_catalog(catalog,{"conferences":[{"title":"KDD","catalog_title":"SIGKDD"}],"catalog_url":"https://example.org/data"},"2026-11-06T00:00:00Z")
        self.assertEqual(len(events),2);self.assertEqual(conferences[0]["conference"],"KDD");self.assertEqual(errors,[])

    def test_source_failure_keeps_previous_data_without_duplicate_placeholders(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);(root/"config").mkdir();(root/"dist/data").mkdir(parents=True)
            config={"catalog_url":"https://example.org/catalog","workshop_url":"https://example.org/workshops","conferences":[{"title":"ICML","catalog_title":"ICML"}],"official_sources":[],"extra_discovery_sources":[]}
            (root/"config/sources.json").write_text(json.dumps(config));(root/"config/extra-events.json").write_text("[]")
            common={"conference":"ICML","year":2020,"title":"Paper","kind":"main","source_type":"ccfddl","url":"https://example.org","source_url":config["catalog_url"],"checked_at":"2020-01-01T00:00:00Z","ccf_rank":"A"}
            previous={"schema_version":1,"catalog_checked_at":"2020-01-01T00:00:00Z","conferences":[{"conference":"ICML","latest_year":2020,"url":"https://example.org","ccf_rank":"A"}],"events":[{**common,"id":"ccf-icml20-0","milestones":[{"kind":"paper","deadline_utc":"2020-01-01T00:00:00Z"}]},{**common,"id":"awaiting-ICML","year":None,"milestones":[]}],"discoveries":[]}
            (root/"dist/data/deadlines.json").write_text(json.dumps(previous))
            args=SimpleNamespace(site_dir=None,previous_url=None,catalog_file=None,workshop_file=None,offline_audit=None)
            with patch.object(update_data,"ROOT",root),patch.object(update_data,"fetch",side_effect=lambda url:{"url":url,"ok":False}),redirect_stdout(StringIO()):
                update_data.run(args)
            result=json.loads((root/"dist/data/deadlines.json").read_text())
            self.assertEqual(len(result["events"]),2)
            self.assertEqual(len({e["id"] for e in result["events"]}),2)
            self.assertTrue(result["events"][0]["stale"])
            self.assertEqual(result["catalog_checked_at"],"2020-01-01T00:00:00Z")

if __name__=="__main__":unittest.main()
