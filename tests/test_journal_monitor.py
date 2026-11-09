import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from journal_monitor import deadlines, eligibility, index_items, monitor, observe_page, public_url

STAMP = "2026-11-07T00:00:00Z"
LATER = "2026-11-07T06:00:00Z"

def page(url, text, links=None):
    return {"url":url,"final_url":url,"ok":True,"http_status":200,"text":text,"content_text":text,"links":links or [],"checked_at":STAMP}

def config(journal="IJCV", rank="A", batch=32):
    return {"journal_monitor":{"enabled":True,"catalog_url":"https://www.ccf.org.cn/Academic_Evaluation/By_category/", "detail_batch_size":batch,
        "journals":[{"id":journal,"ccf_rank":rank}],
        "sources":[{"id":"index","journal":journal,"adapter":"springer","url":"https://link.springer.com/journal/11263/collections"}]}}

class JournalTests(unittest.TestCase):
    def test_date_only_never_becomes_midnight_or_aoe(self):
        item = deadlines("Submission deadline\n15 December 2026")[0]
        self.assertEqual(item["date"],"2026-12-15")
        self.assertIsNone(item["deadline_utc"])
        self.assertIsNone(item["source_timezone"])

    def test_explicit_aoe_gets_shanghai_conversion(self):
        item = deadlines("Submission Deadline: November 20, 2026 at 11:59 PM AoE")[0]
        self.assertEqual(item["shanghai"],"2026-11-21T19:59:00+08:00")
        self.assertEqual(item["precision"],"minute")

    def test_dotted_pm_and_timezone_offset_are_not_confused(self):
        item=deadlines("Submission deadline: November 20, 2026 at 11:59 p.m. AoE")[0]
        self.assertEqual(item["shanghai"],"2026-11-21T19:59:00+08:00")
        no_clock=deadlines("Submission deadline: November 20, 2026 (UTC+05:30)")[0]
        self.assertIsNone(no_clock["deadline_utc"])

    def test_unrelated_timezone_is_not_inherited(self):
        item = deadlines("Publication online at 12:00 UTC\nSubmission deadline: 15 December 2026")[0]
        self.assertIsNone(item["deadline_utc"])

    def test_hyphenated_english_date(self):
        self.assertEqual(deadlines("Submission deadline: 15-August-2026")[0]["date"],"2026-08-15")

    def test_index_closed_status_survives_detail_without_status(self):
        cfg=config();url=cfg["journal_monitor"]["sources"][0]["url"];link="https://link.springer.com/collections/xyz"
        index=page(url,"Collections and calls for papers\nA Molecular Learning Special Issue\nSubmission status Closed",[{"title":"A Molecular Learning Special Issue","url":link}])
        events,_,_=monitor(cfg,{url:index},{},STAMP,lambda u:page(u,"This collection contains published articles on molecular models."))
        self.assertEqual(events[0]["call_status"],"closed")

    def test_old_new_dates_require_review(self):
        self.assertEqual(deadlines("Submission deadline extended from 1 January 2027 to 15 January 2027 at 23:59 AoE"),[])

    def test_revisions_and_proposals_are_not_new_paper_deadlines(self):
        self.assertEqual(deadlines("Revised manuscript deadline: 1 January 2027\nProposal submission deadline: 2 January 2027"),[])

    def test_invitation_restrictions_are_distinct_from_general_invitation(self):
        self.assertEqual(eligibility("Submissions are by invitation only.")[0],"restricted")
        self.assertNotEqual(eligibility("We invite authors to submit original work.")[0],"restricted")

    def test_collection_names_need_no_topic_or_special_issue_keyword(self):
        url=config()["journal_monitor"]["sources"][0]["url"]
        names=["Riemannian Geometry for Learning","Molecular Images and Education"]
        p=page(url,"Collections and calls for papers\n"+"\n".join(names),[{"title":n,"url":"https://link.springer.com/collections/"+str(i)} for i,n in enumerate(names)])
        self.assertEqual([x["title"] for x in index_items(config()["journal_monitor"]["sources"][0],p)],names)

    def test_ieee_general_calls_and_other_journals_are_not_special_issues(self):
        spec={"adapter":"ieee_cs","code":"tk","journal":"TKDE","id":"tkde","url":"https://www.computer.org/calls"}
        p=page(spec["url"],"Publisher call for papers index with journals and special issues",[
            {"title":"Call for Papers: TKDE","url":"https://www.computer.org/digital-library/journals/tk/general"},
            {"title":"Special Issue on Graph Learning","url":"https://www.computer.org/digital-library/journals/tk/graphs"},
            {"title":"Special Issue on Graph Learning","url":"https://www.computer.org/digital-library/journals/ta/graphs"}])
        self.assertEqual(len(index_items(spec,p)),1)

    def test_same_url_changes_and_failed_attempt_keeps_baseline(self):
        url="https://example.org/cfp"
        baseline,change=observe_page(page(url,"Call for Papers\nSubmission deadline: 1 January 2027"),{},STAMP,"CFP","IJCV","call")
        self.assertIsNone(change)
        failed,_=observe_page({"url":url,"ok":False},baseline,LATER,"CFP","IJCV","call")
        self.assertEqual(failed["hash"],baseline["hash"])
        after,change=observe_page(page(url,"Call for Papers\nSubmission deadline: 15 January 2027"),failed,LATER,"CFP","IJCV","call")
        self.assertEqual(change["kind"],"page_changed")
        self.assertIn("15 January",change["summary"])
        self.assertNotIn("body",after)

    def test_http_200_not_found_is_not_successful_monitoring(self):
        spec=config()["journal_monitor"]["sources"][0]
        p=page(spec["url"],"IEEE Computer Society | Page Not Found "+"navigation "*8)
        self.assertEqual(index_items(spec,p),[])

    def test_pr_is_the_only_allowed_explicit_b_rank_exception(self):
        for name in ["PR","OTHER"]:
            cfg=config(name,"B");j=cfg["journal_monitor"]["journals"][0]
            j.update(institution_rank="A",explicit_exception=True)
            spec=cfg["journal_monitor"]["sources"][0]
            if name=="PR":
                monitor(cfg,{spec["url"]:page(spec["url"],"Empty collection index with no current calls for papers.")},{},STAMP,lambda u:{"url":u,"ok":False})
            else:
                with self.assertRaises(ValueError):monitor(cfg,{}, {},STAMP,lambda u:None)

    def test_persisted_queue_checks_other_details_on_next_run(self):
        cfg=config(batch=1);spec=cfg["journal_monitor"]["sources"][0];url=spec["url"]
        links=[{"title":"Molecular Learning "+str(i),"url":"https://link.springer.com/collections/"+str(i)} for i in range(2)]
        p=page(url,"Collections and calls for papers\n"+"\n".join(x["title"] for x in links),links)
        fetched=[]
        def fetch(u):
            fetched.append(u)
            return page(u,"Open call for papers\nSubmission deadline: 15 December 2026")
        events,state,_=monitor(cfg,{url:p},{},STAMP,fetch)
        first=fetched[:];fetched.clear()
        events,state,_=monitor(cfg,{url:p},{"events":events,"monitor":state},LATER,fetch)
        self.assertEqual(len(events),2)
        self.assertNotEqual(first,fetched)
        self.assertEqual(state["details_pending"],1)

    def test_failure_keeps_dates_and_actual_check_time(self):
        cfg=config();url=cfg["journal_monitor"]["sources"][0]["url"];link="https://link.springer.com/collections/xyz"
        index=page(url,"Collections and calls for papers\nA Molecular Learning Special Issue",[{"title":"A Molecular Learning Special Issue","url":link}])
        events,state,_=monitor(cfg,{url:index},{},STAMP,lambda u:page(u,"Open call for papers\nSubmission deadline: 15 December 2026 at 23:59 AoE"))
        result,_,errors=monitor(cfg,{url:{"url":url,"ok":False}}, {"events":events,"monitor":state},LATER,lambda u:{"url":u,"ok":False})
        self.assertTrue(result[0]["stale"])
        self.assertEqual(result[0]["milestones"],events[0]["milestones"])
        self.assertEqual(result[0]["checked_at"],STAMP)
        self.assertTrue(errors)

    def test_private_and_asset_links_are_not_followed(self):
        for url in ["file:///tmp/x","http://127.0.0.1/x","http://localhost/x","https://example.org/cfp.pdf"]:
            self.assertIsNone(public_url(url))

    def test_fallback_is_unverified_and_has_no_invented_countdown(self):
        cfg=config("PR","B");cfg["journal_monitor"]["journals"][0].update(institution_rank="A",explicit_exception=True)
        source={"id":"pr-fallback","journal":"PR","adapter":"huiban","url":"https://www.myhuiban.com/journal/198"}
        cfg["journal_monitor"]["sources"]=[source]
        p=page(source["url"],"Pattern Recognition Special Issues index with a new journal call for papers")
        p["articles"]=[{"id":"issue-1","text":"Special Issue on Geometry\nSubmission Date: 2027-01-01\nAn entire article not copied to output."}]
        events,_,_=monitor(cfg,{source["url"]:p},{},STAMP,lambda u:self.fail("Fallback anchors should not be fetched as publisher pages"))
        self.assertEqual(events[0]["verification"],"discovery_only")
        self.assertIsNone(events[0]["milestones"][0]["deadline_utc"])
        self.assertEqual(events[0]["ccf_rank"],"B")

if __name__=="__main__":unittest.main()
