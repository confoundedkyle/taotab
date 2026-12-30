"""Synthetic vendor-contract fixtures. No real tenant, credentials, or network."""
import base64
import json
import pathlib
import re
import tempfile
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
from recover import *
from test_recover import rows, uid

EMAIL="fake@example.invalid"
DATA=b"synthetic attachment"
OPTS={"notes":True,"files":True,"stages":True}
class Fixture:
    def __init__(self,profile,existing=False):
        self.profile=profile;self.person=existing;self.application=existing;self.closed=False;self.inactive=False;self.duplicate=False
        self.writes=[];self.notes=[];self.files=[];self.calls=[]
        self.job,self.cid,self.aid,self.first,self.target={
          "workable":("job01","person01","person01","screen","interview"),
          "lever":(uid(101),uid(201),uid(201),uid(401),uid(402)),
          "bamboohr":("101","201","201","401","402"),
          "smartrecruiters":("job01","person01","person01","NEW","INTERVIEW"),
          "teamtailor":("101","201","301","401","402"),
          "icims":("101","201","301","401","402"),
          "workday":("a"*32,"b"*32,"c"*32,"SCREEN","INTERVIEW"),
          "successfactors":("101","201","301","401","402"),
          "oracle":("101","201","301","11-21","11-22")
        }[profile]
        self.current=self.first
    def adapter(self):
        h=self.http
        return {
          "workable":lambda:Workable("example","test","member",h),
          "lever":lambda:Lever("us","test",uid(999),h),
          "bamboohr":lambda:BambooHR("example","test",{self.first,self.target},h),
          "smartrecruiters":lambda:SmartRecruiters("test",h),
          "teamtailor":lambda:Teamtailor("eu","test",h),
          "icims":lambda:ICIMS("1","test","test","900",{"901"},self.first,{self.first,self.target},h),
          "workday":lambda:Workday("wd5-services1.myworkday.com","example","ISU","test",{"OPEN"},self.first,{self.first,self.target},"d"*32,h),
          "successfactors":lambda:SuccessFactors("api12.successfactors.com","test",{"OPEN"},{self.first,self.target},h),
          "oracle":lambda:Oracle("example.fa.oraclecloud.com","test",{"10-20"},{self.first,self.target},"PRIVATE_FILE",h)
        }[self.profile]()
    def workspace(self):
        obj=rows(self.profile)
        r,c=obj["records"][:2];r["atsJobId"]=self.job
        c.update(atsCandidateId=self.cid if self.person else "",atsApplicationId=self.aid if self.application else "",atsBaselineStageId=self.first,atsStageId=self.target)
        return obj
    def result(self,value,headers=None):return value,headers or {}
    def set_stage(self,value):assert value in {self.first,self.target};self.current=value
    def file(self,name,data):assert base64.b64decode(data)==DATA;self.files.append(name)
    def http(self,method,url,headers,body):
        u=urllib.parse.urlparse(url);p=u.path;q=dict(urllib.parse.parse_qsl(u.query));self.calls.append((method,p,q))
        if self.profile=="workday":return self.soap(method,u,headers,body)
        if u.netloc=="login.icims.com":
            assert method=="POST" and b"grant_type=client_credentials" in body
            return self.result({"access_token":"unit-test"})
        if method!="GET":self.writes.append((method,p,body))
        func=getattr(self,self.profile)
        return func(method,p,q,body,headers)
    def workable(self,m,p,q,b,h):
        p=p.removeprefix("/spi/v3");c={"id":self.cid,"email":EMAIL,"job":{"shortcode":self.job},"stage":self.current,"stage_kind":"interview","disqualified":self.inactive,"withdrew":False,"hired_at":None}
        if m=="GET":
            if p=="/jobs/"+self.job:return self.result({"shortcode":self.job,"title":"QA","state":"closed" if self.closed else "published"})
            if p=="/jobs/"+self.job+"/stages":return self.result({"stages":[{"slug":self.first,"name":"Screen","kind":"phone-screen"},{"slug":self.target,"name":"Interview","kind":"interview"}]})
            if p=="/candidates":assert q.get("email")==EMAIL and q.get("shortcode")==self.job;return self.result({"candidates":[c]*(2 if self.duplicate else 1) if self.person else []})
            if p=="/candidates/"+self.cid:return self.result(c)
            if p.endswith("/activities"):return self.result({"activities":[{"body":n} for n in self.notes]})
            if p.endswith("/files"):return self.result([{"name":n} for n in self.files])
        if m=="POST" and p=="/jobs/"+self.job+"/candidates":
            assert b=={"candidate":{"name":"Fake Candidate","email":EMAIL},"sourced":True};self.person=self.application=True;self.set_stage(q.get("stage",self.first));return self.result(c)
        if m=="POST" and p.endswith("/move"):
            assert b["member_id"]=="member";self.set_stage(b["target_stage"]);return self.result(None)
        if m=="POST" and p.endswith("/comments"):
            assert b["comment"]["policy"]==["admin","recruiting_admin"]
            a=b["comment"].get("attachment")
            if a:self.file(a["name"],a["data"])
            else:self.notes.append(b["comment"]["body"])
            return self.result({})
        raise AssertionError((m,p,q))
    def lever(self,m,p,q,b,h):
        p=p.removeprefix("/v1");c={"id":self.cid,"emails":[EMAIL],"applications":[{"posting":self.job}], "stage":self.current,"archivedAt":123 if self.inactive else None,"confidentiality":"non-confidential"}
        if m=="GET":
            if p=="/postings/"+self.job:return self.result({"data":{"id":self.job,"text":"QA","state":"closed" if self.closed else "published"}})
            if p=="/opportunities":assert q.get("email")==EMAIL and q.get("expand")=="applications";return self.result({"data":[c]*(2 if self.duplicate else 1) if self.person else [],"hasNext":False})
            if p=="/opportunities/"+self.cid:return self.result({"data":c})
            if p=="/stages":return self.result({"data":[{"id":self.first,"text":"Screen"},{"id":self.target,"text":"Interview"}]})
            if p.endswith("/notes"):return self.result({"data":[{"values":[{"value":n}]} for n in self.notes]})
            if p.endswith("/files"):return self.result({"data":[{"name":n} for n in self.files]})
        if m=="POST" and p=="/opportunities":
            assert b["emails"]==[EMAIL] and b["postings"]==[self.job] and b["origin"]=="sourced" and q["perform_as"]==uid(999)
            self.person=self.application=True;self.set_stage(b.get("stage",self.first));return self.result({"data":{"id":self.cid}})
        if m=="PUT" and p.endswith("/stage"):
            self.set_stage(b["stage"]);return self.result({})
        if m=="POST" and p.endswith("/notes"):
            assert b["secret"] is True and b["notifyFollowers"] is False
            self.notes.append(b["value"]);return self.result({"data":{"noteId":uid(900+len(self.notes))}})
        if m=="POST" and p.endswith("/files"):
            assert DATA in b and "multipart/form-data" in h["Content-Type"]
            self.files.append(re.search(b'filename="([^"]+)"',b)[1].decode());return self.result({})
        raise AssertionError((m,p,q))
    def bamboohr(self,m,p,q,b,h):
        p=p.removeprefix("/api/v1/applicant_tracking")
        c={"id":self.cid,"applicant":{"email":EMAIL},"job":{"id":self.job},"status":{"id":"999" if self.inactive else self.current,"label":"Interview"}}
        if m=="GET":
            if p=="/jobs":return self.result([{"id":self.job,"title":"QA","status":"Closed" if self.closed else "Open"}])
            if p=="/applications":return self.result({"applications":[{"id":self.cid}] if self.person else [],"pagination":{"totalPages":1}})
            if p=="/applications/"+self.cid:return self.result(c)
            if p=="/statuses":return self.result([{"id":self.first,"label":"Screen"},{"id":self.target,"label":"Interview"}])
        if m=="POST" and p=="/application":
            assert b'name="firstName"' in b and b'Fake' in b and EMAIL.encode() in b and b'name="jobId"' in b
            self.person=self.application=True;return self.result({"id":self.cid})
        if m=="POST" and p.endswith("/status"):
            self.set_stage(str(b["status"]));return self.result({"id":8})
        raise AssertionError((m,p,q))
    def smartrecruiters(self,m,p,q,b,h):
        if m=="GET":
            if p=="/jobs/"+self.job:return self.result({"id":self.job,"title":"QA","status":"CLOSED" if self.closed else "SOURCING"})
            if p=="/candidates":assert q["jobId"]==self.job;return self.result({"content":[{"id":self.cid}] if self.person else []})
            if p=="/candidates/"+self.cid:return self.result({"id":self.cid,"email":EMAIL})
            if p=="/candidates/"+self.cid+"/jobs/"+self.job:return self.result({"status":"REJECTED" if self.inactive else self.current})
            if p.endswith("/attachments"):return self.result([{"fileName":f} for f in self.files])
        if m=="POST" and p=="/jobs/"+self.job+"/candidates":
            assert b=={"firstName":"Fake","lastName":"Candidate","email":EMAIL};self.person=self.application=True;return self.result({"id":self.cid})
        if m=="PUT" and p.endswith("/status"):
            self.set_stage(b["status"]);return self.result(None)
        if m=="POST" and p.endswith("/attachments"):
            assert b"GENERIC_FILE" in b and DATA in b
            self.files.append(re.search(b'filename="([^"]+)"',b)[1].decode());return self.result({})
        raise AssertionError((m,p,q))
    def teamtailor(self,m,p,q,b,h):
        p=p.removeprefix("/v1")
        def res(k,i,attrs=None,rels=None):
            return {"type":k,"id":i,"attributes":attrs or {},"relationships":{n:{"data":{"type":n,"id":v}} for n,v in (rels or {}).items()}}
        c=res("candidates",self.cid,{"email":EMAIL});a=res("job-applications",self.aid,{"rejected-at":"2026-01-01" if self.inactive else None},{"candidate":self.cid,"job":self.job,"stage":self.current})
        stage=lambda s:res("stages",s,{"name":"Interview" if s==self.target else "Screen","stage-type":"interview" if s==self.target else "screening"})
        if m=="GET":
            if p=="/jobs/"+self.job:return self.result({"data":res("jobs",self.job,{"title":"QA","status":"closed" if self.closed else "open","human-status":"published"})})
            if p=="/candidates":return self.result({"data":[c]*(2 if self.duplicate else 1) if self.person else []})
            if p=="/candidates/"+self.cid:return self.result({"data":c})
            if p.endswith("/job-applications"):return self.result({"data":[a] if self.application else []})
            if p=="/job-applications/"+self.aid:return self.result({"data":a})
            if p=="/jobs/"+self.job+"/stages":return self.result({"data":[stage(self.first),stage(self.target)]})
            if p.startswith("/stages/"):return self.result({"data":stage(p.rsplit("/",1)[1])})
        if m!="GET":
            assert h["Content-Type"]=="application/vnd.api+json";d=json.loads(b)["data"]
            if p=="/candidates":
                assert d["attributes"]["merge"] is False and d["attributes"]["email"]==EMAIL;self.person=True;return self.result({"data":c})
            if p=="/job-applications":
                r=d["relationships"];assert r["candidate"]["data"]["id"]==self.cid and r["job"]["data"]["id"]==self.job;self.application=True
                self.set_stage(r.get("stage",{}).get("data",{}).get("id",self.first));return self.result({"data":a})
            if p=="/job-applications/"+self.aid:
                self.set_stage(d["relationships"]["stage"]["data"]["id"]);return self.result({"data":a})
        raise AssertionError((m,p,q))
    def icims(self,m,p,q,b,h):
        p=p.removeprefix("/customers/1");person={"id":int(self.cid),"email":EMAIL};app={"id":int(self.aid),"associatedprofile":{"id":int(self.cid)},"baseprofile":{"id":int(self.job)},"status":{"id":"999" if self.inactive else self.current,"value":"Interview"}}
        if m=="GET":
            if p=="/jobs/"+self.job:return self.result({"id":int(self.job),"jobtitle":"QA","folder":{"id":"902" if self.closed else "901"}})
            if p=="/search/people":assert EMAIL in q["searchJson"] and q["staleness"]=="0";return self.result({"searchResults":[{"id":self.cid}]*(2 if self.duplicate else 1) if self.person else []})
            if p=="/people/"+self.cid:return self.result(person)
            if p=="/search/applicantworkflows":return self.result({"searchResults":[{"id":self.aid}] if self.application else []})
            if p=="/applicantworkflows/"+self.aid:return self.result(app)
        if m=="POST" and p=="/people":
            assert b["firstname"]=="Fake" and b["email"]==EMAIL and b["folder"]["id"]=="900";self.person=True
            return self.result(None,{"Location":"https://api.icims.com/customers/1/people/"+self.cid})
        if m=="POST" and p=="/applicantworkflows":
            assert b["baseprofile"]==int(self.job) and b["associatedprofile"]==int(self.cid);self.application=True;self.set_stage(b["status"]["id"])
            return self.result(None,{"Location":"https://api.icims.com/customers/1/applicantworkflows/"+self.aid})
        if m=="PATCH" and p=="/applicantworkflows/"+self.aid:self.set_stage(b["status"]["id"]);return self.result(None)
        raise AssertionError((m,p,q))
    def soap(self,m,u,h,b):
        assert m=="POST" and u.path=="/ccx/service/example/Recruiting/v45.2"
        x=ET.fromstring(b);req=list(x.find("{"+SOAP+"}Body"))[0];op=req.tag.split("}")[1].removesuffix("_Request")
        env=ET.Element("{"+SOAP+"}Envelope");resp=wx(ET.SubElement(env,"{"+SOAP+"}Body"),op+"_Response")
        if op.startswith("Get_"):
            rr=wx(resp,"Response_Results");wx(rr,"Total_Pages","1");data=wx(resp,"Response_Data")
            if op=="Get_Job_Requisitions":
                j=wx(data,"Job_Requisition");wref(j,"Job_Requisition_Reference",self.job);d=wx(j,"Job_Requisition_Data")
                wref(d,"Job_Requisition_Status_Reference","CLOSED" if self.closed else "OPEN","Job_Requisition_Status_ID")
                detail=wx(d,"Job_Requisition_Detail_Data");wx(detail,"Job_Posting_Title","QA");wx(detail,"Available_for_Recruiting","false" if self.closed else "true");wx(detail,"Confidential_Job_Requisition","false")
            if op=="Get_Candidates" and self.person:
                for _ in range(2 if self.duplicate else 1):
                    c=wx(data,"Candidate");wref(c,"Candidate_Reference",self.cid);d=wx(c,"Candidate_Data");wx(wx(d,"Contact_Data"),"Email_Address",EMAIL)
                    wx(wx(d,"Status_Data"),"Withdrawn","true" if self.inactive else "false")
                    if self.application:
                        a=wx(d,"Job_Application_Data");wref(a,"Job_Application_Reference",self.aid);ap=wx(a,"Job_Applied_To_Data")
                        wref(ap,"Job_Requisition_Reference",self.job);wref(ap,"Stage_Reference",self.current,"Recruiting_Stage_ID")
            if op=="Get_Candidate_Attachments":
                for f in self.files:wx(wx(wx(wx(data,"Candidate_Attachment"),"Candidate_Attachment_Data"),"Attachment_Data"),"Filename",f)
        else:
            self.writes.append((op,req))
            assert req.get("{"+WD+"}Add_Only")=="true"
            if op=="Put_Candidate":
                assert wtext(req,"Candidate_Data/Contact_Data/Email_Address")==EMAIL
                assert wtext(req,"Candidate_Data/Name_Data/Legal_Name/Name_Detail_Data/First_Name")=="Fake"
                assert wid(req,"Candidate_Data/Job_Application_Data/Job_Applied_To_Data/Job_Requisition_Reference")==self.job
                self.set_stage(wid(req,"Candidate_Data/Job_Application_Data/Job_Applied_To_Data/Stage_Reference","Recruiting_Stage_ID"));self.person=self.application=True;wref(resp,"Candidate_Reference",self.cid)
            elif op=="Put_Candidate_Attachment":
                assert wid(req,"Candidate_Reference")==self.cid and wid(req,"Candidate_Attachment_Data/Document_Category_Reference")=="d"*32
                self.file(wtext(req,"Candidate_Attachment_Data/Attachment_Data/Filename"),wtext(req,"Candidate_Attachment_Data/Attachment_Data/File_Content"))
            else:raise AssertionError(op)
        return self.result(env)
    def successfactors(self,m,p,q,b,h):
        p=p.removeprefix("/odata/v2");a={"applicationId":self.aid,"candidateId":self.cid,"jobReqId":self.job,"appStatusSetItemId":self.current,"anonymizedFlag":"2" if self.inactive else "0"}
        if m=="GET":
            if p.startswith("/JobRequisition("):return self.result({"d":{"jobReqId":self.job,"internalStatus":"CLOSED" if self.closed else "OPEN"}})
            if p.startswith("/Candidate("):return self.result({"d":{"candidateId":self.cid,"primaryEmail":EMAIL}})
            if p=="/Candidate":return self.result({"d":{"results":[{"candidateId":self.cid,"primaryEmail":EMAIL}] if self.person else []}})
            if p=="/JobApplication":return self.result({"d":{"results":[a] if self.application else []}})
            if p.startswith("/JobApplication("):return self.result({"d":a})
        if m=="MERGE" and p.startswith("/JobApplication("):
            assert set(b)=={"appStatusSetItemId"};self.set_stage(b["appStatusSetItemId"]);return self.result(None)
        raise AssertionError((m,p,q))
    def oracle(self,m,p,q,b,h):
        p=p.removeprefix("/hcmRestApi/resources/11.13.18.05");phase,state=map(int,self.current.split("-"))
        a={"JobApplicationId":int(self.aid),"CandidatePersonId":int(self.cid),"RequisitionId":int(self.job),"PhaseId":phase,"StateId":state,"PhaseName":"Screening","StateName":"Interview","ConfirmedFlag":True,"DisqualifiedFlag":self.inactive,"ProcessId":9}
        def listed(items):return self.result({"items":items,"hasMore":False})
        if m=="GET":
            if p=="/recruitingJobRequisitions":return listed([{"RequisitionId":int(self.job),"Title":"QA","PhaseId":10,"StateId":20 if not self.closed else 99,"PhaseName":"Open","StateName":"Posted","CandidateSelectionProcessId":9}])
            if p=="/recruitingCandidates":return listed([{"PersonId":int(self.cid),"Email":EMAIL,"CandidateNumber":"123"}] if self.person else [])
            if p=="/recruitingJobApplications":return listed([a] if self.application else [])
            if p=="/recruitingJobApplications/"+self.aid:return self.result(a)
            if p.endswith("/child/attachments"):return listed([{"FileName":n} for n in self.files])
        if m=="POST" and p.endswith("/action/move"):
            assert h["Content-Type"]=="application/vnd.oracle.adf.action+json";d=json.loads(b);self.set_stage(str(d["phaseId"])+"-"+str(d["stateId"]));return self.result({})
        if m=="POST" and p.endswith("/child/attachments"):
            assert b["CategoryName"]=="PRIVATE_FILE";self.file(b["FileName"],b["FileContents"]);return self.result({})
        raise AssertionError((m,p,q))

PROVIDERS=["workable","lever","bamboohr","smartrecruiters","teamtailor","icims","workday","successfactors","oracle"]
def exercise(case,profile,existing):
    f=Fixture(profile,existing);api=f.adapter();obj=f.workspace();p=plan(obj,"synthetic",api,OPTS)
    case.assertEqual(f.writes,[])
    if not existing and not api.can_create_application:
        case.assertFalse(p["work"]);return
    case.assertEqual(len(p["work"]),1,p["manualReview"])
    case.assertEqual(p["work"][0]["operations"],(["move_stage"] if api.can_move else []) if existing else ["create_candidate","create_application"])
    with tempfile.TemporaryDirectory() as tmp:
        result=apply(obj,p,api,Journal(pathlib.Path(tmp)/"j"))
        case.assertEqual(result[0][1:3],[f.cid,f.aid])
        case.assertTrue(f.person and f.application)
        case.assertEqual(len(f.files),1 if api.can_files else 0)
        case.assertEqual(len(f.notes),4 if api.can_notes else 0)
        obj["records"][1].update(atsCandidateId=f.cid,atsApplicationId=f.aid,atsBaselineStageId=f.current,atsStageId=f.current)
        before=len(f.writes);p2=plan(obj,"synthetic",api,OPTS)
        case.assertFalse(p2["work"][0]["operations"]);case.assertFalse(p2["work"][0]["notes"]);case.assertFalse(p2["work"][0]["files"])
        apply(obj,p2,api,Journal(pathlib.Path(tmp)/"j"))
        case.assertEqual(len(f.writes),before)

class TestExpanded(unittest.TestCase):
    def test_wrong_baseline_no_move(self):
        for profile in PROVIDERS:
            with self.subTest(profile=profile):
                f=Fixture(profile,True);api=f.adapter();obj=f.workspace();obj["records"][1]["atsBaselineStageId"]="wrong"
                p=plan(obj,"x",api,OPTS);self.assertEqual(len(p["work"]),1);self.assertNotIn("move_stage",p["work"][0]["operations"]);self.assertEqual(f.writes,[])
    def test_closed_jobs_and_inactive_candidates(self):
        for profile in PROVIDERS:
            with self.subTest(profile=profile):
                f=Fixture(profile,True);f.closed=True;api=f.adapter();self.assertFalse(plan(f.workspace(),"x",api,OPTS)["work"]);self.assertFalse(f.writes)
                f.closed=False;f.inactive=True;self.assertFalse(plan(f.workspace(),"x",api,OPTS)["work"]);self.assertFalse(f.writes)
    def test_wrong_application_id(self):
        for profile in PROVIDERS:
            with self.subTest(profile=profile):
                f=Fixture(profile,True);api=f.adapter();obj=f.workspace();obj["records"][1]["atsApplicationId"]="wrong"
                self.assertFalse(plan(obj,"x",api,OPTS)["work"]);self.assertFalse(f.writes)
    def test_open_workday_candidate_missing_application(self):
        f=Fixture("workday",True);f.application=False;api=f.adapter();self.assertFalse(plan(f.workspace(),"x",api,OPTS)["work"]);self.assertFalse(f.writes)
    def test_unverified_hosts_block_without_network(self):
        for url in ["http://api.ashbyhq.com","https://evil.example","https://api.ashbyhq.com.evil.example","https://u:p@api.ashbyhq.com"]:
            with self.subTest(url=url),self.assertRaises(RecoveryError):HTTP()("GET",url,{})
    def test_terminal_stage_names(self):
        for label in ["Offer","Hired","Rejected","Withdrawn","Closed","Onboarding","Cancelled","Disqualified","Archived"]:
            self.assertFalse(stage_name_safe(label),label)
    def test_duplicate_email_matches(self):
        for profile in ["workable","lever","teamtailor","icims","workday"]:
            with self.subTest(profile=profile):
                f=Fixture(profile,True);f.duplicate=True;obj=f.workspace();obj["records"][1].update(atsCandidateId="",atsApplicationId="")
                self.assertFalse(plan(obj,"x",f.adapter(),OPTS)["work"]);self.assertFalse(f.writes)

for provider in PROVIDERS:
    for existing in (False,True):
        def t(self,p=provider,e=existing):exercise(self,p,e)
        setattr(TestExpanded,"test_"+provider+("_existing" if existing else "_new"),t)

if __name__=="__main__":unittest.main()
