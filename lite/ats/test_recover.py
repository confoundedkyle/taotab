"""Synthetic API-contract / orchestration tests. No network or real ATS credentials."""
import base64
import json
import pathlib
import tempfile
import unittest
import urllib.parse
import uuid
from recover import Ashby, Greenhouse, Journal, RecoveryError, apply, plan, load_state, marker, doc_filename, write_csv, preview_rows, safe_cell, main

def uid(n): return str(uuid.UUID(int=n))
def rows(profile, existing=False, baseline=False):
    gh=profile=="greenhouse"
    job="101" if gh else uid(101)
    cand="201" if gh else uid(201)
    app="301" if gh else uid(301)
    a="401" if gh else uid(401)
    b="402" if gh else uid(402)
    return {"format":"plan-b-ta/1","settings":{"atsProfile":profile},"activity":[],"records":[
        {"id":"r","kind":"reqs","rev":1,"title":"Synthetic Engineer","atsId":"REQ-1","atsJobId":job,
         "status":"Open"},
        {"id":"c","kind":"candidates","rev":1,"name":"Fake Candidate","firstName":"Fake","lastName":"Candidate",
         "email":"fake@example.invalid","reqId":"r","status":"Active","stage":"Interview","atsCandidateId":cand if existing else "",
         "atsApplicationId":app if existing else "","atsStageId":b,"atsBaselineStageId":a if baseline else "",
         "updated":"2026-12-29T20:00:00Z","nextAction":"Synthetic follow-up"},
        {"id":"n","kind":"notes","rev":1,"reqId":"r","candidateId":"c","author":"Synthetic Recruiter","role":"Recruiter","text":"Private sample"},
        {"id":"d","kind":"documents","rev":1,"reqId":"r","candidateId":"c","title":"Sample","filename":"sample.txt","category":"Resume",
         "content":base64.b64encode(b"synthetic attachment").decode(),"size":20},
        {"id":"f","kind":"feedback","rev":1,"candidateId":"c","interviewId":"i","interviewer":"Synthetic Panelist",
         "recommendation":"Yes","text":"Synthetic feedback","scores":"[]"},
        {"id":"i","kind":"interviews","rev":1,"reqId":"r","candidateId":"c","title":"Synthetic interview","status":"Completed","when":"2026-12-29T10:30"}
    ]}
class MockATS:
    def __init__(self,profile,existing=False):
        self.profile=profile; self.gh=profile=="greenhouse"; self.writes=[];self.calls=[]
        self.job=101 if self.gh else uid(101);self.candidate=201 if self.gh else uid(201)
        self.app=301 if self.gh else uid(301);self.first=401 if self.gh else uid(401);self.target=402 if self.gh else uid(402)
        self.person=existing;self.application=existing;self.current=self.first;self.notes=[];self.files=[];self.multiple=False;self.closed=False;self.fail_write=False
    def job_data(self):
        return {"id":self.job,"name":"Synthetic Engineer","title":"Synthetic Engineer","status":("closed" if self.closed else "open") if self.gh else ("Closed" if self.closed else "Open"),
                "requisition_id":"REQ-1","customRequisitionId":"REQ-1","defaultInterviewPlanId":uid(500)}
    def candidate_data(self):
        return {"id":self.candidate,"email_addresses":[{"value":"fake@example.invalid"}]} if self.gh else {"id":self.candidate,"emailAddresses":[{"value":"fake@example.invalid"}],"applicationIds":[self.app] if self.application else [],"fileHandles":[{"name":f} for f in self.files]}
    def app_data(self):
        if self.gh:return {"id":self.app,"candidate_id":self.candidate,"job_id":self.job,"status":"in_process","prospect":False,"job_interview_stage_id":self.current}
        return {"id":self.app,"candidate":{"id":self.candidate},"job":{"id":self.job},"status":"Active","currentInterviewStage":{"id":self.current}}
    def http(self,method,url,headers,body):
        u=urllib.parse.urlparse(url);p=u.path;q=dict(urllib.parse.parse_qsl(u.query));self.calls.append((method,p))
        def ok(x):return (x,{}) if self.gh else ({"success":True,"results":x,"moreDataAvailable":False},{})
        def write():
            self.writes.append((p,body))
            if self.fail_write:raise RecoveryError("Simulated timeout")
        if u.netloc=="auth.greenhouse.io":
            assert body==b"grant_type=client_credentials" and headers["Authorization"].startswith("Basic ")
            return {"access_token":"fake-test-token"},{}
        if self.gh:
            assert headers["Authorization"]=="Bearer fake-test-token"
            if method=="GET":
                if p=="/v3/jobs":return ok([self.job_data()])
                if p=="/v3/candidates":return ok(([self.candidate_data()]* (2 if self.multiple else 1)) if self.person else [])
                if p=="/v3/applications":return ok([self.app_data()] if self.application else [])
                if p=="/v3/job_interview_stages":return ok([{"id":self.first,"name":"Screen"},{"id":self.target,"name":"Interview"}])
                if p=="/v3/notes":return ok([{"body":x} for x in self.notes])
                if p=="/v3/attachments":return ok([{"filename":x} for x in self.files])
            write()
            if p=="/v3/candidates":
                assert body["application"]["job_id"]==self.job and body["first_name"]=="Fake" and body["last_name"]=="Candidate"
                assert body["email_addresses"][0]["type"]=="other"
                self.person=self.application=True;self.current=body["application"].get("initial_stage_id",self.first)
                return ok({"candidate":self.candidate_data(),"application":self.app_data()})
            if p=="/v3/applications":
                assert body["candidate_id"]==self.candidate and body["job_id"]==self.job
                self.application=True;self.current=body.get("initial_stage_id",self.first);return ok(self.app_data())
            if p==f"/v3/applications/{self.app}/move":
                assert body["from_stage_id"]==self.current and body["to_stage_id"]==self.target
                self.current=body["to_stage_id"];return None,{}
            if p=="/v3/notes":
                assert body["visibility"]=="private" and body["note_type"]=="NOTE" and body["application_id"]==self.app
                self.notes.append(body["body"]);return ok({"id":999+len(self.notes)})
            if p=="/v3/attachments":
                assert body["type"]=="other" and body["visibility"]=="admin_only" and base64.b64decode(body["content"])==b"synthetic attachment"
                self.files.append(body["filename"]);return ok({"id":989})
        else:
            assert headers["Authorization"].startswith("Basic ")
            if p in ["/job.info","/job.list"]:return ok(self.job_data() if p.endswith(".info") else [self.job_data()])
            if p=="/candidate.info":return ok(self.candidate_data())
            if p=="/candidate.search":return ok(([self.candidate_data()]*(2 if self.multiple else 1)) if self.person else [])
            if p=="/application.info":return ok(self.app_data())
            if p=="/interviewStage.list":return ok([{"id":self.first,"title":"Screen","type":"Active","isArchived":False},{"id":self.target,"title":"Interview","type":"Active","isArchived":False}])
            if p=="/candidate.listNotes":return ok([{"content":n} for n in self.notes])
            write()
            if p=="/candidate.create":
                assert body=={"name":"Fake Candidate","email":"fake@example.invalid"}
                self.person=True;return ok(self.candidate_data())
            if p=="/application.create":
                assert body["candidateId"]==self.candidate and body["jobId"]==self.job
                self.application=True;self.current=body.get("interviewStageId",self.first);return ok(self.app_data())
            if p=="/application.changeStage":
                assert body["applicationId"]==self.app
                self.current=body["interviewStageId"];return ok(self.app_data())
            if p=="/candidate.createNote":
                assert body["isPrivate"] is True and body["sendNotifications"] is False
                self.notes.append(body["note"]);return ok({"id":uid(1000+len(self.notes))})
            if p=="/candidate.uploadFile":
                assert b"synthetic attachment" in body and b'name="file"' in body
                import re
                self.files.append(re.search(b'filename="([^"]+)"',body)[1].decode());return ok(self.candidate_data())
        raise AssertionError((method,p,body))
    def adapter(self):
        return Greenhouse("fake-id","fake-secret",self.http) if self.gh else Ashby("fake-key",self.http)

class TestRecovery(unittest.TestCase):
    opts={"notes":True,"files":True,"stages":True}
    def run_case(self,profile,existing):
        mock=MockATS(profile,existing);api=mock.adapter();obj=rows(profile,existing,True)
        p=plan(obj,"hash",api,self.opts)
        self.assertEqual(mock.writes,[])
        self.assertEqual(len(p["work"]),1)
        self.assertEqual(p["work"][0]["operations"],["move_stage"] if existing else ["create_candidate","create_application"])
        with tempfile.TemporaryDirectory() as tmp:
            j=Journal(pathlib.Path(tmp)/"journal.jsonl")
            apply(obj,p,api,j)
            self.assertTrue(mock.person and mock.application)
            self.assertEqual(mock.current,mock.target)
            self.assertEqual(len(mock.notes),4)
            self.assertEqual(len(mock.files),1)
            count=len(mock.writes)
            again=plan(obj,"hash",api,self.opts)
            apply(obj,again,api,Journal(pathlib.Path(tmp)/"journal.jsonl"))
            self.assertEqual(len(mock.writes),count)
    def test_ashby_new(self): self.run_case("ashby",False)
    def test_ashby_existing(self): self.run_case("ashby",True)
    def test_greenhouse_new(self): self.run_case("greenhouse",False)
    def test_greenhouse_existing(self): self.run_case("greenhouse",True)
    def test_protects_conflicting_stage_without_baseline(self):
        for profile in ("ashby","greenhouse"):
            mock=MockATS(profile,True);p=plan(rows(profile,True,False),"hash",mock.adapter(),self.opts)
            self.assertNotIn("move_stage",p["work"][0]["operations"])
            self.assertTrue(any("baseline" in r["reason"] for r in p["manualReview"]))
    def test_duplicate_and_closed_job_no_action(self):
        for profile in ["ashby","greenhouse"]:
            mock=MockATS(profile,True);mock.multiple=True
            obj=rows(profile,False);p=plan(obj,"hash",mock.adapter(),self.opts);self.assertEqual(p["work"],[])
            mock.multiple=False;mock.closed=True
            p=plan(obj,"hash",mock.adapter(),self.opts);self.assertEqual(p["work"],[])
            self.assertEqual(mock.writes,[])
    def test_default_no_optional_writes(self):
        mock=MockATS("greenhouse",True);api=mock.adapter();obj=rows("greenhouse",True,True)
        p=plan(obj,"hash",api,{"notes":False,"files":False,"stages":False})
        self.assertEqual(p["work"][0]["operations"],[]);self.assertEqual(p["work"][0]["notes"],[]);self.assertEqual(p["work"][0]["files"],[])
        with tempfile.TemporaryDirectory() as tmp: apply(obj,p,api,Journal(pathlib.Path(tmp)/"journal"))
        self.assertEqual(mock.writes,[])
    def test_no_live_write_after_uncertain_operation(self):
        mock=MockATS("ashby");api=mock.adapter();obj=rows("ashby")
        p=plan(obj,"hash",api,self.opts);mock.fail_write=True
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"journal"
            with self.assertRaises(RecoveryError):apply(obj,p,api,Journal(path))
            self.assertEqual(len(mock.writes),1)
            with self.assertRaises(RecoveryError):Journal(path)
    def test_demo_refused_and_no_invalid_doc(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"workspace.json";obj=rows("ashby");obj["fictionalDemo"]=True
            path.write_text(json.dumps(obj))
            with self.assertRaises(RecoveryError):load_state(path)
            del obj["fictionalDemo"];obj["records"][3]["size"]=100
            path.write_text(json.dumps(obj))
            with self.assertRaises(RecoveryError):load_state(path)
    def test_greenhouse_requires_reviewed_names(self):
        mock=MockATS("greenhouse");obj=rows("greenhouse");obj["records"][1]["lastName"]=""
        p=plan(obj,"hash",mock.adapter(),self.opts);self.assertEqual(p["work"],[])
    def test_explicit_identity_mismatch(self):
        mock=MockATS("greenhouse",True);obj=rows("greenhouse",True);obj["records"][1]["email"]="other@example.invalid"
        p=plan(obj,"hash",mock.adapter(),self.opts);self.assertEqual(p["work"],[])
    def test_reconciled_revision_not_reposted(self):
        mock=MockATS("greenhouse",True);obj=rows("greenhouse",True,True)
        for r in obj["records"]:r["reconciledRev"]=r["rev"]
        p=plan(obj,"hash",mock.adapter(),self.opts);self.assertEqual(p["work"][0]["operations"],[]);self.assertEqual(p["work"][0]["notes"],[]);self.assertEqual(p["work"][0]["files"],[])
    def test_review_csv_and_result_mapping(self):
        from unittest.mock import patch
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);workspace=root/"workspace.json";plan_path=root/"plan.json"
            workspace.write_text(json.dumps(rows("greenhouse")))
            mock=MockATS("greenhouse");api=mock.adapter()
            with patch("recover.credentials",return_value=api),patch.object(sys,"argv",["recover.py","plan",str(workspace),"--plan",str(plan_path),"--include-notes","--include-files","--allow-stage-moves"]):
                main()
            self.assertTrue(plan_path.exists());self.assertTrue(plan_path.with_suffix(".review.csv").exists())
            self.assertFalse(mock.writes)
            with patch("recover.credentials",return_value=api),patch("builtins.input",return_value="APPLY"),patch.object(sys,"argv",["recover.py","apply",str(workspace),"--plan",str(plan_path)]):
                main()
            self.assertIn("201,301",plan_path.with_suffix(".results.csv").read_text())
            self.assertEqual(safe_cell("=1+1"),"'=1+1");self.assertEqual(safe_cell(0),"0")
    def test_pdf_extension_survives_long_name(self):
        self.assertTrue(doc_filename({"id":"x","rev":1,"filename":"a"*300+".pdf"}).endswith(".pdf"))

if __name__=="__main__":unittest.main(verbosity=2)
