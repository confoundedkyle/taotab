#!/usr/bin/env python3
"""taoTAB recovery connector: local, review-first, no secrets written to disk."""
import argparse
import base64
import collections
import csv
import datetime
import getpass
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

MAX_STATE = 16 * 1024 * 1024
MAX_DOC = 512 * 1024
PROFILES = {"ashby", "greenhouse"}
VERSION = "taotab-ats-plan/1"

class RecoveryError(Exception):
    pass

class Review(RecoveryError):
    pass

def need(value, message):
    if not value:
        raise RecoveryError(message)
    return value

def string(value):
    return str(value or "").strip()

def norm(value):
    return string(value).casefold()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def issue(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())

def safe_cell(value):
    text="" if value is None else str(value)
    return "'"+text if re.match(r"^\s*[=+\-@]",text) else text

def write_csv(path, headers, rows):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(headers)
        writer.writerows([[safe_cell(v) for v in row] for row in rows])
        f.flush();os.fsync(f.fileno())

def preview_rows(p):
    return [[w["record"],w["name"],w["jobTitle"],w["job"],w["candidate"],w["application"],
             ", ".join(w["operations"]) or "Existing verified mapping",w["stageBefore"],w["stageTarget"],
             len(w["notes"]),len(w["files"]),""] for w in p["work"]]+[
             [m["record"],"","","","","","Manual review","","","","",m["reason"]] for m in p["manualReview"]]

def load_state(path):
    with open(path, "rb") as f:
        raw = f.read(MAX_STATE + 1)
    need(len(raw) <= MAX_STATE, "Workspace exceeds 16 MiB.")
    obj = json.loads(raw)
    need(isinstance(obj, dict) and obj.get("format") == "plan-b-ta/1",
         "Extract workspace.json from the recovery package (not an encrypted backup).")
    need(isinstance(obj.get("settings"), dict) and obj["settings"].get("atsProfile") in PROFILES,
         "Select Ashby or Greenhouse in taoTAB Settings, then export a new recovery package.")
    need(not obj.get("fictionalDemo") and not obj["settings"].get("fictionalDemo"), "Demo data must never be uploaded to a live ATS.")
    rows = obj.get("records")
    need(isinstance(rows, list) and len(rows) <= 10000, "Invalid record list.")
    ids = set()
    for r in rows:
        need(isinstance(r, dict) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", string(r.get("id")))
             and r["id"] not in ids and type(r.get("rev")) is int and r["rev"] > 0,
             "Invalid or duplicate record identity.")
        ids.add(r["id"])
        need(r.get("kind") in {"reqs","candidates","interviews","panelists","documents","feedback","notes","incident"},
             "Unknown record type.")
        if r["kind"] == "documents":
            need(type(r.get("size")) is int and 1 <= r["size"] <= MAX_DOC, "Invalid document size.")
            need(len(base64.b64decode(r.get("content",""), validate=True)) == r["size"], "Invalid document bytes.")
    return obj, sha(raw)

def doc_filename(r):
    name = re.sub(r"\.{2,}", "_", re.sub(r"[^A-Za-z0-9._-]", "_", string(r.get("filename")))).lstrip(".") or "attachment"
    if len(name)>110:
        stem,ext=os.path.splitext(name)
        name=stem[:max(1,110-len(ext[:12]))]+ext[:12]
    return f"taotab-{r['id']}-{r['rev']}-{name}"

def reconciled(r):
    return r.get("reconciledRev")==r.get("rev")

def marker(r):
    return f"[taoTAB recovery {r['kind']} {r['id']} rev {r['rev']}]"

def note_text(r, all_rows):
    if r["kind"] == "notes":
        text = f"Team note by {r.get('author','')} ({r.get('role','')})\n{r.get('text','')}"
    elif r["kind"] == "feedback":
        interview = all_rows.get(r.get("interviewId"), {})
        text = (f"Historical panel feedback — not a native scorecard\nInterview: {interview.get('title','')}\n"
                f"Original interviewer: {r.get('interviewer','')}\nRecommendation: {r.get('recommendation','')}\n"
                f"Focus: {r.get('focus','')}\nScores: {r.get('scores','')}\nEvidence:\n{r.get('text','')}")
    elif r["kind"] == "interviews":
        text = (f"Historical interview record — no calendar invitation sent\n{r.get('title','')}\n"
                f"When: {r.get('when','')} {r.get('timezone','')}\nStatus: {r.get('status','')}\n"
                f"Panel: {r.get('panel','')}\nFocus: {r.get('focus','')}")
    else:
        text = (f"Outage continuity candidate summary\nLocal stage: {r.get('stage','')}\n"
                f"Local status: {r.get('status','')}\nOriginal source: {r.get('source','')}\n"
                f"Owner: {r.get('owner','')}\nDue: {r.get('due','')}\nNext action: {r.get('nextAction','')}")
    return f"{marker(r)}\nOriginal last update: {r.get('updated','')}\n{text}"

def basic(user, password=""):
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RecoveryError("Unexpected HTTP redirect; stopped before forwarding credentials.")

class HTTP:
    """Only the two documented provider hosts; no arbitrary endpoints or retries of writes."""
    def __init__(self):
        self.client = urllib.request.build_opener(NoRedirect())
    def __call__(self, method, url, headers, body=None):
        u = urllib.parse.urlparse(url)
        need(u.scheme == "https" and u.netloc in {"api.ashbyhq.com","harvest.greenhouse.io","auth.greenhouse.io"},
             "Unsupported API host.")
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            headers = {**headers, "Content-Type":"application/json"}
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            with self.client.open(req, timeout=45) as response:
                raw = response.read(20 * 1024 * 1024 + 1)
                need(len(raw) <= 20 * 1024 * 1024, "API response too large.")
                return (json.loads(raw) if raw else None), dict(response.headers.items())
        except urllib.error.HTTPError as e:
            # Response bodies can contain sensitive candidate details or secrets.
            raise RecoveryError(f"ATS returned HTTP {e.code}; review permissions, request and live ATS before retrying.") from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise RecoveryError(f"ATS request failed ({type(e).__name__}); outcome may be uncertain. Do not blindly retry.") from None

class Ashby:
    name = "ashby"
    def __init__(self, key, http=None):
        self.http = http or HTTP()
        self.headers = {"Authorization":basic(key), "Accept":"application/json; version=1"}
        self._jobs = None
    def call(self, endpoint, body=None, multipart=None):
        headers = self.headers
        if multipart:
            body, ct = multipart
            headers = {**headers,"Content-Type":ct}
        out,_ = self.http("POST","https://api.ashbyhq.com/"+endpoint,headers,body if body is not None else {})
        need(isinstance(out,dict) and out.get("success") is True and "results" in out,
             "Ashby returned an error or unexpected response; inspect its API logs before retry.")
        return out
    def listed(self, ep, params=None, paged=True):
        results=[]; cursor=None
        for _ in range(200):
            data=self.call(ep,{**(params or {}),**({"cursor":cursor} if cursor else {})})
            need(isinstance(data["results"],list),"Unexpected Ashby list result.")
            results.extend(data["results"])
            if not data.get("moreDataAvailable"):
                return results
            if not paged:
                raise Review("Too many matches; use the explicit ATS ID.")
            cursor=data.get("nextCursor")
            need(cursor,"Ashby pagination missing a cursor.")
        raise RecoveryError("Ashby list pagination limit exceeded.")
    def jobs(self, r):
        if r.get("atsJobId"):
            result=self.call("job.info",{"jobId":self.id(r["atsJobId"])})["results"]
            return [result] if str(result.get("id"))==r["atsJobId"] else []
        if not string(r.get("atsId")): return []
        if self._jobs is None:
            self._jobs=self.listed("job.list",{"status":["Open"],"limit":100})
        return [j for j in self._jobs if string(j.get("customRequisitionId"))==string(r["atsId"])]
    def id(self,v):
        try: return str(uuid.UUID(str(v)))
        except ValueError: raise Review("Expected an Ashby UUID, not a display requisition number.") from None
    def candidates(self,r):
        if r.get("atsCandidateId"):
            return [self.call("candidate.info",{"candidateId":self.id(r["atsCandidateId"])})["results"]]
        return self.listed("candidate.search",{"email":r["email"],"limit":100},False)
    def emails(self,c):
        return [norm(x.get("value")) for x in c.get("emailAddresses",[]) if isinstance(x,dict)]
    def applications(self,c):
        need(isinstance(c.get("applicationIds"),list),"Ashby candidate response omitted applications.")
        return [self.call("application.info",{"applicationId":self.id(i)})["results"] for i in c["applicationIds"]]
    def app_candidate(self,a): return string(a.get("candidate",{}).get("id"))
    def app_job(self,a): return string(a.get("job",{}).get("id"))
    def app_stage(self,a): return string((a.get("currentInterviewStage") or {}).get("id"))
    def active(self,a): return a.get("status") in {"Active","Lead"}
    def job_open(self,j): return j.get("status")=="Open"
    def stage_list(self,j):
        return self.listed("interviewStage.list",{"interviewPlanId":self.id(j["defaultInterviewPlanId"])})
    def stage_safe(self,s):
        return s.get("type") in {"Active","Lead"} and not s.get("isArchived") and bool(s.get("title")) and not re.search(r"offer|hire|reject|archiv|clos",norm(s.get("title")))
    def stage_name(self,s): return string(s.get("title"))
    def note_list(self,cid): return [string(n.get("content")) for n in self.listed("candidate.listNotes",{"candidateId":cid,"limit":100})]
    def file_list(self,cid,aid):
        c=self.call("candidate.info",{"candidateId":cid})["results"]
        need(isinstance(c.get("fileHandles"),list),"Ashby fileHandles unavailable; use manual attachments.")
        return [string(f.get("name")) for f in c["fileHandles"]]
    def create_candidate(self,r,job,target):
        c=self.call("candidate.create",{"name":r["name"],"email":r["email"]})["results"]
        need(c.get("id"),"Ashby candidate response lacks ID.")
        return string(c["id"]),None
    def create_application(self,cid,job,target):
        body={"candidateId":cid,"jobId":job}
        if target: body["interviewStageId"]=target
        a=self.call("application.create",body)["results"]
        need(a.get("id"),"Ashby application response lacks ID.")
        return a
    def move(self,aid,from_id,to_id):
        current=self.call("application.info",{"applicationId":aid})["results"]
        need(self.active(current) and self.app_stage(current)==from_id,"Ashby application stage changed; stopped.")
        return self.call("application.changeStage",{"applicationId":aid,"interviewStageId":to_id})["results"]
    def add_note(self,cid,aid,text):
        return self.call("candidate.createNote",{"candidateId":cid,"note":text,"isPrivate":True,"sendNotifications":False})["results"]
    def add_file(self,cid,aid,r,name):
        boundary="taotab-"+uuid.uuid4().hex
        file=base64.b64decode(r["content"],validate=True)
        body=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"candidateId\"\r\n\r\n{cid}\r\n"
              f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
              "Content-Type: application/octet-stream\r\n\r\n").encode()+file+f"\r\n--{boundary}--\r\n".encode()
        return self.call("candidate.uploadFile",multipart=(body,f"multipart/form-data; boundary={boundary}"))["results"]

class Greenhouse:
    name = "greenhouse"
    def __init__(self,key,secret,http=None):
        self.http=http or HTTP()
        result,_=self.http("POST","https://auth.greenhouse.io/token",
                           {"Authorization":basic(key,secret),"Content-Type":"application/x-www-form-urlencoded","Accept":"application/json"},
                           b"grant_type=client_credentials")
        need(isinstance(result,dict) and result.get("access_token"),"Greenhouse did not return a token.")
        self.headers={"Authorization":"Bearer "+result["access_token"],"Accept":"application/json"}
    def call(self,method,path,params=None,body=None):
        if not path.startswith("/v3/"): raise RecoveryError("Invalid Greenhouse route.")
        url="https://harvest.greenhouse.io"+path
        if params: url+="?"+urllib.parse.urlencode(params)
        return self.http(method,url,self.headers,body)
    def listed(self,path,params=None):
        url=path; query=params or {}; all_rows=[]
        for _ in range(200):
            rows,headers=self.call("GET",url,query)
            need(isinstance(rows,list),"Unexpected Greenhouse list response.")
            all_rows.extend(rows)
            link=next((v for k,v in headers.items() if k.lower()=="link"),"")
            match=re.search(r'<([^>]+)>\s*;\s*rel="?next"?',link)
            if not match: return all_rows
            parsed=urllib.parse.urlparse(match.group(1))
            need(parsed.scheme=="https" and parsed.netloc=="harvest.greenhouse.io" and parsed.path==path,
                 "Invalid pagination URL.")
            url=path
            query=dict(urllib.parse.parse_qsl(parsed.query))
        raise RecoveryError("Greenhouse pagination limit exceeded.")
    def id(self,v):
        if not re.fullmatch(r"[1-9][0-9]{0,17}",str(v)):
            raise Review("Expected a numeric Greenhouse API ID, not a display requisition number.")
        return int(v)
    def jobs(self,r):
        if r.get("atsJobId"): return self.listed("/v3/jobs",{"ids":self.id(r["atsJobId"])})
        if not string(r.get("atsId")): return []
        return self.listed("/v3/jobs",{"requisition_id":r["atsId"]})
    def candidates(self,r):
        if r.get("atsCandidateId"): return self.listed("/v3/candidates",{"ids":self.id(r["atsCandidateId"])})
        return self.listed("/v3/candidates",{"email":r["email"]})
    def emails(self,c): return [norm(x.get("value")) for x in c.get("email_addresses",[]) if isinstance(x,dict)]
    def applications(self,c): return self.listed("/v3/applications",{"candidate_ids":c["id"]})
    def app_candidate(self,a): return string(a.get("candidate_id"))
    def app_job(self,a): return string(a.get("job_id"))
    def app_stage(self,a): return string(a.get("job_interview_stage_id"))
    def active(self,a): return a.get("status")=="in_process" and a.get("prospect") is False
    def job_open(self,j): return j.get("status")=="open" and not j.get("is_template") and not j.get("template")
    def stage_list(self,j): return self.listed("/v3/job_interview_stages",{"job_ids":j["id"]})
    def stage_name(self,s): return string(s.get("name"))
    def stage_safe(self,s): return bool(s.get("name")) and not re.search(r"offer|hire|reject|archiv|clos",norm(s["name"]))
    def note_list(self,cid): return [string(n.get("body")) for n in self.listed("/v3/notes",{"candidate_ids":cid})]
    def file_list(self,cid,aid): return [string(n.get("filename")) for n in self.listed("/v3/attachments",{"application_ids":aid})]
    def create_candidate(self,r,job,target):
        app={"job_id":self.id(job)}
        if target: app["initial_stage_id"]=self.id(target)
        body={"first_name":r["firstName"],"last_name":r["lastName"],"email_addresses":[{"value":r["email"],"type":"other"}],"application":app}
        out,_=self.call("POST","/v3/candidates",body=body)
        need(isinstance(out,dict) and out.get("candidate",{}).get("id") and out.get("application",{}).get("id"),
             "Greenhouse create response lacks IDs.")
        return string(out["candidate"]["id"]),out["application"]
    def create_application(self,cid,job,target):
        body={"candidate_id":self.id(cid),"job_id":self.id(job)}
        if target: body["initial_stage_id"]=self.id(target)
        out,_=self.call("POST","/v3/applications",body=body)
        need(isinstance(out,dict) and out.get("id"),"Greenhouse application response lacks ID.")
        return out
    def move(self,aid,from_id,to_id):
        self.call("POST",f"/v3/applications/{self.id(aid)}/move",body={"from_stage_id":self.id(from_id),"to_stage_id":self.id(to_id)})
        rows=self.listed("/v3/applications",{"ids":self.id(aid)})
        need(len(rows)==1,"Could not verify Greenhouse stage move.")
        return rows[0]
    def add_note(self,cid,aid,text):
        out,_=self.call("POST","/v3/notes",body={"candidate_id":self.id(cid),"application_id":self.id(aid),
                "body":text,"note_type":"NOTE","visibility":"private"})
        need(isinstance(out,dict) and out.get("id"),"Greenhouse note response lacks ID.")
        return out
    def add_file(self,cid,aid,r,name):
        out,_=self.call("POST","/v3/attachments",body={"application_id":self.id(aid),"filename":name,
                  "type":"other","visibility":"admin_only","content":r["content"]})
        need(isinstance(out,dict) and out.get("id"),"Greenhouse attachment response lacks ID.")
        return out

def plan(obj, digest, api, options):
    all_rows={r["id"]:r for r in obj["records"]}
    live=[r for r in obj["records"] if not r.get("archivedAt")]
    email_counts=collections.Counter(norm(r.get("email")) for r in live if r["kind"]=="candidates")
    work=[]; manual=[]
    def pending(r,reason): manual.append({"record":r["id"],"kind":r["kind"],"reason":reason})
    eligible=set()
    for c in [r for r in live if r["kind"]=="candidates"]:
        try:
            r=all_rows.get(c.get("reqId"),{})
            if r.get("kind")!="reqs" or r.get("archivedAt") or r.get("status")!="Open":
                raise Review("Requisition missing, archived or not locally open.")
            if c.get("status")!="Active" or c.get("stage")=="Closed":
                raise Review("Non-active/closed candidate; restore disposition manually.")
            email=norm(c.get("email"))
            if not re.fullmatch(r"[^@\s]+@[^@\s]+",email) or email_counts[email]!=1:
                raise Review("Missing/invalid or duplicate workspace email; identify manually.")
            jobs=api.jobs(r)
            if len(jobs)!=1 or not api.job_open(jobs[0]):
                raise Review("No unique open ATS job; enter its actual job ID.")
            j=jobs[0]; jid=string(j["id"])
            found=api.candidates(c)
            if len(found)>1: raise Review("Multiple ATS candidate matches.")
            person=found[0] if found else None
            if not person and (c.get("atsCandidateId") or c.get("atsApplicationId") or c.get("atsId")):
                raise Review("Existing ATS reference not found by email; do not recreate automatically.")
            if person and email not in api.emails(person):
                raise Review("ATS candidate identity/email does not match.")
            cid=string(person["id"]) if person else None
            if person and c.get("atsCandidateId") and string(c["atsCandidateId"])!=cid:
                raise Review("Explicit candidate ID did not match.")
            apps=api.applications(person) if person else []
            need(all(api.app_candidate(a)==cid for a in apps),"ATS returned an application for another candidate.")
            same=[a for a in apps if api.app_job(a)==jid]
            if len(same)>1: raise Review("Multiple applications on destination job; choose manually.")
            app=same[0] if same else None
            if c.get("atsApplicationId") and (not app or string(app["id"])!=string(c["atsApplicationId"])):
                raise Review("Explicit application ID does not match candidate/job.")
            if app and not api.active(app): raise Review("ATS application inactive; do not reopen automatically.")
            if reconciled(c) and not app: raise Review("Candidate already marked reconciled locally but application missing; review manually.")
            if not app and c.get("atsId"): raise Review("Existing generic candidate reference without matching application; review manually.")
            if not person and api.name=="greenhouse" and not (string(c.get("firstName")) and string(c.get("lastName"))):
                raise Review("Greenhouse requires reviewed first and last names; enter both in Lite.")
            aid=string(app["id"]) if app else None
            target=None; current=api.app_stage(app) if app else None
            if options["stages"] and c.get("atsStageId") and not reconciled(c):
                stages=api.stage_list(j)
                s=[s for s in stages if string(s.get("id"))==string(c["atsStageId"]) and api.stage_safe(s)]
                if len(s)!=1:
                    pending(c,"Configured stage not a verified non-terminal job stage.")
                elif app and current!=string(c["atsStageId"]) and current!=string(c.get("atsBaselineStageId")):
                    pending(c,"Live stage differs from recorded pre-outage baseline; do not move.")
                else: target=string(s[0]["id"])
            if not target and not reconciled(c):
                pending(c,"Stage and final disposition require review; no automatic stage move.")
            if not reconciled(c) and any(c.get(k) for k in ("source","owner","due","nextAction")):
                pending(c,"Source, owner and next action are preserved in reports or optional private notes, not assigned as native ATS fields.")
            ops=[]
            if not cid: ops.append("create_candidate")
            if not aid: ops.append("create_application")
            if app and target and target!=current: ops.append("move_stage")
            notes=[]; files=[]
            related=[x for x in live if x.get("candidateId")==c["id"] and not reconciled(x)]
            if options["notes"]:
                existing_notes=api.note_list(cid) if cid else []
                for n in ([] if reconciled(c) else [c])+[x for x in related if x["kind"] in {"interviews","feedback","notes"}]:
                    if not any(marker(n) in text for text in existing_notes):
                        notes.append(n["id"])
            else:
                for n in related:
                    if n["kind"] in {"feedback","notes","interviews"}: pending(n,"Private history note not enabled.")
            if options["files"]:
                names=api.file_list(cid,aid) if cid and (aid or api.name=="ashby") else []
                for x in related:
                    if x["kind"]=="documents" and doc_filename(x) not in names: files.append(x["id"])
            else:
                for x in related:
                    if x["kind"]=="documents": pending(x,"Attachment upload not enabled.")
            work.append({"record":c["id"],"name":c["name"],"job":jid,"jobTitle":j.get("title") or j.get("name"),
                         "candidate":cid,"application":aid,"stageBefore":current,"stageTarget":target,
                         "operations":ops,"notes":notes,"files":files})
            eligible.add(c["id"])
        except Review as e: pending(c,str(e))
    for r in live:
        if reconciled(r): continue
        if r["kind"] in {"reqs","panelists","incident"}: pending(r,"Manual record: approvals, roster and outage state are not automatically modified.")
        elif r["kind"] in {"interviews","feedback","notes","documents"} and r.get("candidateId") not in eligible:
            pending(r,"No verified candidate/application mapping; use recovery files.")
    for r in obj["records"]:
        if r.get("archivedAt"): pending(r,"Archived local record; no write.")
    return {"format":VERSION,"profile":api.name,"workspaceSha256":digest,"options":options,"work":work,"manualReview":manual}

class Journal:
    def __init__(self,path):
        self.path=path
        self.pending=set()
        if path.exists():
            with path.open(encoding="utf-8") as f:
                for line in f:
                    row=json.loads(line)
                    if row["status"]=="started": self.pending.add(row["op"])
                    elif row["status"]=="verified": self.pending.discard(row["op"])
        need(not self.pending,"A previous write was started but not verified. Inspect ATS and archive the journal only after resolving it.")
    def log(self,op,status,result=None):
        entry={"at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"op":op,"status":status}
        if result: entry["result"]=result
        fd=os.open(self.path,os.O_WRONLY|os.O_APPEND|os.O_CREAT,0o600)
        with os.fdopen(fd,"a",encoding="utf-8") as f:
            f.write(json.dumps(entry)+"\n");f.flush();os.fsync(f.fileno())
    def write(self,op,fn,verify):
        self.log(op,"started")
        value=fn()
        result=verify(value)
        self.log(op,"verified",result)
        return value

def apply(obj, approved, api, journal):
    rows={r["id"]:r for r in obj["records"]}
    results=[]
    for w in approved["work"]:
        r=rows[w["record"]]; cid=w["candidate"]; aid=w["application"]; jid=w["job"]; target=w["stageTarget"]
        def validate_app(a,expected_cid,stage=None):
            need(a and a.get("id") and api.app_candidate(a)==expected_cid and api.app_job(a)==jid and api.active(a),
                 "Application response does not match approved candidate/job/status. Inspect ATS.")
            if stage: need(api.app_stage(a)==stage,"ATS did not confirm requested stage; inspect ATS.")
            return {"candidate":expected_cid,"application":string(a["id"])}
        if "create_candidate" in w["operations"]:
            # Recheck email before creating. Never post a duplicate after an uncertain write.
            need(not api.candidates(r),"Candidate appeared since plan; regenerate plan.")
            def verify_new(v):
                new_cid,new_app=v
                need(new_cid,"Missing new candidate ID.")
                found=api.candidates({**r,"atsCandidateId":new_cid})
                need(len(found)==1 and string(found[0]["id"])==new_cid and norm(r["email"]) in api.emails(found[0]),
                     "Could not verify created candidate identity.")
                return validate_app(new_app,new_cid,target) if new_app else {"candidate":new_cid}
            cid,app=journal.write(r["id"]+":create_candidate",lambda:api.create_candidate(r,jid,target),verify_new)
            if app: aid=string(app["id"])
        if "create_application" in w["operations"] and not aid:
            found=api.candidates({**r,"atsCandidateId":cid})
            need(len(found)==1 and norm(r["email"]) in api.emails(found[0]),"Candidate mapping changed.")
            need(not any(api.app_job(a)==jid for a in api.applications(found[0])),"Application appeared since plan.")
            app=journal.write(r["id"]+":create_application",lambda:api.create_application(cid,jid,target),
                              lambda a:validate_app(a,cid,target))
            aid=string(app["id"])
        need(cid and aid,"No verified candidate/application target.")
        # Recheck mapped live candidate and application just before follow-up writes.
        current_people=api.candidates({**r,"atsCandidateId":cid})
        need(len(current_people)==1 and norm(r["email"]) in api.emails(current_people[0]),"Candidate mapping changed.")
        current_apps=[a for a in api.applications(current_people[0]) if string(a.get("id"))==aid]
        need(len(current_apps)==1,"Application no longer found.")
        validate_app(current_apps[0],cid)
        if "move_stage" in w["operations"]:
            need(api.app_stage(current_apps[0])==w["stageBefore"],"Application stage changed since plan.")
        if "move_stage" in w["operations"]:
            journal.write(r["id"]+":move_stage",lambda:api.move(aid,w["stageBefore"],target),
                          lambda a:validate_app(a,cid,target))
        for rid in w["notes"]:
            n=rows[rid]; text=note_text(n,rows)
            if any(marker(n) in t for t in api.note_list(cid)): continue
            journal.write(rid+":note",lambda:api.add_note(cid,aid,text),
                          lambda v: {"candidate":cid,"application":aid,"note":string(need(v.get("id"),"No note ID returned."))})
        for rid in w["files"]:
            x=rows[rid]; filename=doc_filename(x)
            if filename in api.file_list(cid,aid): continue
            journal.write(rid+":file",lambda:api.add_file(cid,aid,x,filename),
                          lambda v: {"candidate":cid,"application":aid,"filename":need(filename in api.file_list(cid,aid) and filename,"Uploaded file not verified.")})
        results.append([r["id"],cid,aid,target or api.app_stage(current_apps[0]),", ".join(w["operations"]) or "Existing mapping",len(w["notes"]),len(w["files"])])
        print(f"Verified {r['id']} -> candidate {cid}, application {aid}.")
    print("Completed approved operations. Review manualReview and verify ATS before marking records reconciled in Lite.")
    return results

def credentials(profile):
    if profile=="ashby":
        return Ashby(os.getenv("ASHBY_API_KEY") or getpass.getpass("Ashby API key (not saved): "))
    return Greenhouse(os.getenv("GREENHOUSE_CLIENT_ID") or getpass.getpass("Greenhouse client ID (not saved): "),
                      os.getenv("GREENHOUSE_CLIENT_SECRET") or getpass.getpass("Greenhouse client secret (not saved): "))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["plan","apply"])
    parser.add_argument("workspace",type=pathlib.Path)
    parser.add_argument("--plan",type=pathlib.Path,default=pathlib.Path("ats-plan.json"))
    parser.add_argument("--include-notes",action="store_true",help="Private history notes, not scorecards")
    parser.add_argument("--include-files",action="store_true",help="Authorized candidate attachments only; visibility varies")
    parser.add_argument("--allow-stage-moves",action="store_true",help="Explicit mapped active stages only; ATS automations may send emails")
    args=parser.parse_args()
    obj,digest=load_state(args.workspace)
    profile=obj["settings"]["atsProfile"]
    options={"notes":args.include_notes,"files":args.include_files,"stages":args.allow_stage_moves}
    if args.command=="apply":
        approved=json.loads(args.plan.read_text(encoding="utf-8"))
        need(approved.get("format")==VERSION and approved.get("workspaceSha256")==digest and approved.get("profile")==profile,
             "Plan is invalid or belongs to another workspace. Generate a fresh plan.")
        options=approved["options"]
        need(set(options)=={"notes","files","stages"} and all(type(x) is bool for x in options.values()),"Invalid plan options.")
    else:
        need(not args.plan.exists() and not args.plan.with_suffix(".review.csv").exists(),"Plan or review CSV already exists; choose another --plan path.")
    api=credentials(profile)
    fresh=plan(obj,digest,api,options)
    if args.command=="plan":
        issue(args.plan,fresh)
        write_csv(args.plan.with_suffix(".review.csv"),["Local ID","Candidate","ATS job","Job ID","Candidate ID","Application ID","Proposed actions","Baseline stage","Target stage","New notes","New files","Review reason"],preview_rows(fresh))
        print(f"Read-only plan and review CSV saved: {args.plan} ({len(fresh['work'])} matched records, {len(fresh['manualReview'])} review items). No ATS writes.")
        return
    need(fresh==approved,"Live ATS state or mapping changed since preview. Generate a new plan; nothing written.")
    print(f"Approved plan: {len(fresh['work'])} records. ATS rules can send emails or trigger workflows; verify settings and permissions.")
    print(f"Private notes: {options['notes']}; attachments: {options['files']}; mapped stage changes: {options['stages']}.")
    need(input("Type APPLY to authorize these writes to your organization's live ATS: ").strip()=="APPLY","Cancelled; no ATS writes.")
    # Recheck again after the operator's review/confirmation, not only before it.
    if hasattr(api,"_jobs"): api._jobs=None
    need(plan(obj,digest,api,options)==approved,"Live ATS state changed during approval; generate a new plan.")
    results_path=args.plan.with_suffix(".results.csv")
    need(not results_path.exists(),"Results CSV already exists. Generate a fresh plan to continue recovery.")
    # Journal and lock live beside the workspace, independent of the selected plan filename.
    journal_path=args.workspace.with_name("taotab-write-journal.jsonl")
    lock=args.workspace.with_name("taotab-recovery.lock")
    fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    os.close(fd)
    try:
        results=apply(obj,approved,api,Journal(journal_path))
        write_csv(results_path,["Local candidate ID","ATS candidate ID","ATS application ID","Verified stage ID","Record actions","Planned note count","Planned file count"],results)
        print("Results mapping saved:",results_path)
    finally:
        lock.unlink(missing_ok=True)

if __name__=="__main__":
    try: main()
    except (RecoveryError,ValueError,KeyError,TypeError,OSError) as e:
        print("Stopped:",str(e) if isinstance(e,RecoveryError) else type(e).__name__+". Verify local files or ATS response; no automatic retries.",file=sys.stderr)
        sys.exit(1)
