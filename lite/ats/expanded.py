# Additional provider adapters. This file is embedded into recover.py by sync_connectors.py.
# Each adapter validates provider-specific identifiers and never guesses a hiring decision.

def safe_id(value):
    v=string(value)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",v): raise Review("Invalid provider ID; enter its exact internal ID.")
    return v

def numeric(value):
    v=safe_id(value)
    if not re.fullmatch(r"[1-9][0-9]{0,17}",v): raise Review("Expected a positive numeric provider ID.")
    return int(v)

def uuid_id(value):
    try: return str(uuid.UUID(string(value)))
    except ValueError: raise Review("Expected an actual provider UUID.") from None

def subdomain(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}",string(value)): raise RecoveryError("Invalid tenant subdomain.")
    return value

def array_of(obj,*keys):
    if isinstance(obj,list): return obj
    need(isinstance(obj,dict),"Unexpected ATS list object.")
    for k in keys:
        if isinstance(obj.get(k),list): return obj[k]
    raise RecoveryError("ATS list schema not recognized; stopped rather than assuming no matches.")

def first_value(obj,*keys):
    for k in keys:
        if isinstance(obj,dict) and obj.get(k) is not None: return obj[k]
    return None

def required_config(env,label,secret=False):
    value=os.getenv(env)
    if value: return value
    value=(getpass.getpass(label+" (not saved): ") if secret else input(label+" (not saved): ")).strip()
    return need(value,f"{env} required.")

def configured_ids(value):
    return {safe_id(v.strip()) for v in value.split(",") if v.strip()}

def stage_name_safe(value):
    return bool(string(value)) and not re.search(r"offer|hire[ds]?\b|rejected|reject\b|withdraw|archiv|clos|disqual|cancel|onboard",norm(value))

def file_allowed(r):
    return os.path.splitext(string(r.get("filename")))[1].lower() in {".pdf",".doc",".docx",".txt",".csv",".xlsx",".pptx"}

def multipart(fields, file_field=None, filename=None, content=None):
    boundary="taotab-"+uuid.uuid4().hex
    parts=[]
    for k,v in fields.items():
        need(re.fullmatch(r"[A-Za-z0-9_\[\]-]+",k),"Invalid multipart field.")
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    if file_field:
        need(re.fullmatch(r"[A-Za-z0-9_.\-]+",filename or ""),"Unsafe upload filename.")
        parts.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode(),content,b"\r\n"])
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts),f"multipart/form-data; boundary={boundary}"

class Provider:
    can_notes=False
    can_files=False
    can_stages=False
    can_move=False
    can_create_application=True
    def __init__(self,base,headers,http=None):
        self.base=base.rstrip("/")
        self.headers=headers
        self.http=http or HTTP()
        self.job=None
    def set_job(self,j): self.job=j
    def request(self,method,path,params=None,body=None,content_type=None,headers=None):
        need(path.startswith("/") and not path.startswith("//") and ".." not in path,"Unsafe API path.")
        h={**self.headers,**(headers or {})}
        if content_type: h["Content-Type"]=content_type
        url=self.base+path
        if params: url+="?"+urllib.parse.urlencode(params,doseq=True)
        return self.http(method,url,h,body)
    def get(self,path,params=None): return self.request("GET",path,params)[0]
    def change(self,method,path,body=None,params=None,content_type=None):
        return self.request(method,path,params,body,content_type)[0]
    def same_page(self,next_url,path):
        # Follow only the same vendor host and exact resource; never follow an arbitrary link with credentials.
        parsed=urllib.parse.urlparse(urllib.parse.urljoin(self.base+"/",next_url))
        target=urllib.parse.urlparse(self.base+path)
        need(parsed.scheme==target.scheme and parsed.netloc==target.netloc and parsed.path==target.path,
             "Unexpected pagination URL.")
        return dict(urllib.parse.parse_qsl(parsed.query,keep_blank_values=True))
    def file_supported(self,r): return file_allowed(r)
    def stage_name(self,s): return string(first_value(s,"name","title","label"))
    def stage_safe(self,s): return stage_name_safe(self.stage_name(s))
    def app_candidate(self,a): return string(a.get("_candidate"))
    def app_job(self,a): return string(a.get("_job"))
    def app_stage(self,a): return string(a.get("_stage"))
    def active(self,a): return a.get("_active") is True
    def emails(self,c): return [norm(e) for e in c.get("_emails",[]) if string(e)]

class ScopedProvider(Provider):
    """Provider candidates/opportunities/application records are job scoped. Use same record ID for both mappings."""
    single_record=True
    def applications(self,c): return [c]
    def create_application(self,cid,job,target):
        raise RecoveryError("This provider creates a job-scoped candidate/application in one call.")

class Workable(ScopedProvider):
    name="workable";can_notes=True;can_files=True;can_stages=True;can_move=True
    def __init__(self,tenant,token,member,http=None):
        self.member=safe_id(member)
        super().__init__("https://"+subdomain(tenant)+".workable.com/spi/v3",{"Authorization":"Bearer "+token,"Accept":"application/json"},http)
    def listed(self,path,key,params=None):
        rows=[];q=dict(params or {})
        for _ in range(200):
            d=self.get(path,q);rows.extend(array_of(d,key))
            n=d.get("paging",{}).get("next") if isinstance(d,dict) else None
            if not n: return rows
            q=self.same_page(n,path)
        raise RecoveryError("Workable pagination limit exceeded.")
    def jobs(self,r):
        code=string(r.get("atsJobId") or r.get("atsId"))
        if not code: return []
        d=self.get("/jobs/"+safe_id(code));need(isinstance(d,dict),"Workable job schema.")
        if d.get("shortcode")!=code: return []
        return [{**d,"id":code}]
    def job_open(self,j): return j.get("state")=="published"
    def normalize(self,d):
        need(isinstance(d,dict) and d.get("id") and isinstance(d.get("job"),dict),"Workable candidate response missing scope.")
        return {**d,"_emails":[d.get("email")],"_candidate":string(d["id"]),"_job":string(d["job"].get("shortcode")),
                "_stage":string(d.get("stage")),"_active":d.get("disqualified") is False and d.get("withdrew") is not True and not d.get("hired_at") and stage_name_safe(d.get("stage_kind") or d.get("stage"))}
    def candidates(self,r):
        ref=r.get("atsCandidateId") or r.get("atsApplicationId")
        if ref: return [self.normalize(self.get("/candidates/"+safe_id(ref)))]
        candidates=self.listed("/candidates","candidates",{"email":r["email"],"shortcode":self.job["id"],"limit":100})
        return [self.normalize(x) for x in candidates]
    def stage_list(self,j): return [{**x,"id":x["slug"]} for x in self.listed("/jobs/"+safe_id(j["id"])+"/stages","stages")]
    def stage_safe(self,s): return s.get("kind") in {"sourced","applied","shortlisted","assessment","phone-screen","interview"} and super().stage_safe(s)
    def create_candidate(self,r,job,target):
        self.change("POST","/jobs/"+safe_id(job)+"/candidates",{"candidate":{"name":r["name"],"email":r["email"]},"sourced":True},{"stage":target} if target else None)
        found=self.candidates(r);need(len(found)==1,"Workable created candidate not uniquely visible; inspect ATS.")
        return string(found[0]["id"]),found[0]
    def move(self,aid,from_id,to_id):
        c=self.normalize(self.get("/candidates/"+safe_id(aid)));need(self.active(c) and self.app_stage(c)==from_id,"Workable stage changed.")
        self.change("POST","/candidates/"+safe_id(aid)+"/move",{"member_id":self.member,"target_stage":to_id})
        return self.normalize(self.get("/candidates/"+safe_id(aid)))
    def note_list(self,cid): return [string(x.get("body")) for x in self.listed("/candidates/"+safe_id(cid)+"/activities","activities",{"actions":"comment"})]
    def file_list(self,cid,aid): return [string(x.get("name")) for x in self.listed("/candidates/"+safe_id(cid)+"/files","files")]
    def add_note(self,cid,aid,text):
        # Restricted to designated admin/recruiting admin and never @mention.
        self.change("POST","/candidates/"+safe_id(cid)+"/comments",{"member_id":self.member,
            "comment":{"body":text.replace("@","＠"),"policy":["admin","recruiting_admin"]}})
        need(any(text.replace("@","＠").strip() in x for x in self.note_list(cid)),"Workable comment not confirmed.")
        return {"id":sha(text.encode())[:16]}
    def add_file(self,cid,aid,r,name):
        return self.change("POST","/candidates/"+safe_id(cid)+"/comments",{"member_id":self.member,
            "comment":{"body":"taoTAB historical attachment "+name,"policy":["admin","recruiting_admin"],
                       "attachment":{"name":name,"data":r["content"]}}})

class Lever(ScopedProvider):
    name="lever";can_notes=True;can_files=True;can_stages=True;can_move=True
    def __init__(self,region,key,actor,http=None):
        need(region in {"us","eu"},"Lever region must be us or eu.")
        self.actor=uuid_id(actor)
        super().__init__(("https://api.eu.lever.co" if region=="eu" else "https://api.lever.co")+"/v1",{"Authorization":basic(key),"Accept":"application/json"},http)
    def single(self,path,params=None): 
        out=self.get(path,params);need(isinstance(out,dict) and isinstance(out.get("data"),dict),"Lever single response shape.")
        return out["data"]
    def listed(self,path,params=None):
        q=dict(params or {});rows=[]
        for _ in range(200):
            d=self.get(path,q);rows.extend(array_of(d,"data"))
            if isinstance(d,list) or not d.get("hasNext"): return rows
            need(d.get("next"),"Lever pagination cursor missing.");q["offset"]=d["next"]
        raise RecoveryError("Lever pagination limit exceeded.")
    def jobs(self,r):
        if r.get("atsJobId"): p=[self.single("/postings/"+uuid_id(r["atsJobId"]))]
        elif r.get("atsId"):
            p=[j for j in self.listed("/postings") if r["atsId"]==j.get("reqCode") or r["atsId"] in (j.get("requisitionCodes") or [])]
        else:return []
        return [{**x,"title":x.get("text")} for x in p]
    def job_open(self,j): return j.get("state") in {"published","internal","unlisted"} and j.get("confidentiality")!="confidential"
    def normalize(self,d):
        need(isinstance(d,dict) and d.get("id") and isinstance(d.get("applications"),list),"Lever opportunity missing application relation.")
        aid=string(d["id"])
        apps=d["applications"]
        if apps and isinstance(apps[0],str): apps=self.listed("/opportunities/"+uuid_id(aid)+"/applications")
        jobs={string(a.get("posting")) if not isinstance(a.get("posting"),dict) else string(a["posting"].get("id")) for a in apps if isinstance(a,dict)}
        jobs.discard("")
        # Do not attach files or move a shared opportunity covering multiple postings.
        job=next(iter(jobs)) if len(jobs)==1 else ""
        return {**d,"_emails":d.get("emails",[]),"_candidate":aid,"_job":job,"_stage":string(d.get("stage") if not isinstance(d.get("stage"),dict) else d["stage"].get("id")),
                "_active":"archivedAt" in d and d["archivedAt"] is None and not d.get("isAnonymized") and d.get("confidentiality")!="confidential"}
    def candidates(self,r):
        ref=r.get("atsCandidateId") or r.get("atsApplicationId")
        if ref: return [self.normalize(self.single("/opportunities/"+uuid_id(ref),{"expand":"applications"}))]
        # Include all email matches (not merely current active); absence requires authorized read coverage.
        found=self.listed("/opportunities",{"email":r["email"],"expand":"applications","confidentiality":"all"})
        matches=[self.normalize(x) for x in found]
        scoped=[x for x in matches if x["_job"]==self.job["id"]]
        if any(not x["_job"] for x in matches): raise Review("An ambiguous, multi-posting or posting-less Lever opportunity needs manual review.")
        return scoped
    def stage_list(self,j): return self.listed("/stages")
    def stage_safe(self,s): return stage_name_safe(first_value(s,"text","name"))
    def create_candidate(self,r,job,target):
        data={"name":r["name"],"emails":[r["email"]],"postings":[job],"origin":"sourced"}
        if target:data["stage"]=target
        out=self.change("POST","/opportunities",data,{"perform_as":self.actor})
        need(isinstance(out,dict) and isinstance(out.get("data"),dict) and out["data"].get("id"),"Lever opportunity ID missing.")
        c=self.normalize(self.single("/opportunities/"+uuid_id(out["data"]["id"]),{"expand":"applications"}))
        return string(c["id"]),c
    def move(self,aid,from_id,to_id):
        p="/opportunities/"+uuid_id(aid);old=self.normalize(self.single(p,{"expand":"applications"}))
        need(self.active(old) and old["_job"]==self.job["id"] and old["_stage"]==from_id,"Lever stage or posting changed.")
        self.change("PUT",p+"/stage",{"stage":to_id},{"perform_as":self.actor})
        return self.normalize(self.single(p,{"expand":"applications"}))
    def note_list(self,cid): return [string(v.get("value")) for n in self.listed("/opportunities/"+uuid_id(cid)+"/notes") for v in n.get("values",[]) if not n.get("deletedAt")]
    def file_list(self,cid,aid): return [string(n.get("name")) for n in self.listed("/opportunities/"+uuid_id(cid)+"/files")]
    def file_supported(self,r): return os.path.splitext(string(r.get("filename")))[1].lower() in {".pdf",".doc",".docx",".txt"}
    def add_note(self,cid,aid,text):
        out=self.change("POST","/opportunities/"+uuid_id(cid)+"/notes",{"value":text.replace("@","＠"),"secret":True,"notifyFollowers":False},{"perform_as":self.actor})
        need(isinstance(out,dict) and out.get("data",{}).get("noteId"),"Lever note ID missing.")
        return {"id":out["data"]["noteId"]}
    def add_file(self,cid,aid,r,name):
        body,ct=multipart({},"file",name,base64.b64decode(r["content"],validate=True))
        return self.change("POST","/opportunities/"+uuid_id(cid)+"/files",body,{"perform_as":self.actor},ct)

class BambooHR(ScopedProvider):
    name="bamboohr";can_stages=True;can_move=True
    def __init__(self,tenant,key,active_ids,http=None):
        self.allowed={str(numeric(x)) for x in active_ids}
        need(self.allowed,"BambooHR active status IDs must be configured by your ATS admin.")
        super().__init__("https://"+subdomain(tenant)+".bamboohr.com/api/v1/applicant_tracking",{"Authorization":basic(key,"x"),"Accept":"application/json"},http)
    def jobs(self,r):
        if not (r.get("atsJobId") or r.get("atsId")):return []
        jid=str(numeric(r.get("atsJobId") or r.get("atsId")))
        d=self.get("/jobs",{"statusGroups":"Open"})
        return [x for x in array_of(d,"jobs","data") if string(x.get("id"))==jid]
    def job_open(self,j):
        st=first_value(j,"status","jobStatus","statusGroup")
        if isinstance(st,dict):st=first_value(st,"label","name","status")
        return norm(st)=="open"
    def normalize(self,d):
        if "application" in d and isinstance(d["application"],dict):d=d["application"]
        person=d.get("applicant") or d.get("candidate") or d
        job=d.get("job") or d.get("jobOpening") or {}
        st=d.get("status") or d.get("applicationStatus") or {}
        if not isinstance(st,dict):st={"id":d.get("statusId"),"label":st}
        jid=string(first_value(job,"id","jobId") or d.get("jobId"))
        aid=string(first_value(d,"id","applicationId"))
        sid=string(first_value(st,"id","statusId") or d.get("statusId"))
        need(aid and jid and sid and isinstance(person,dict),"BambooHR application response lacks IDs.")
        return {**d,"id":aid,"_emails":[person.get("email"),person.get("emailAddress")],"_candidate":aid,"_job":jid,
                "_stage":sid,"_active":sid in self.allowed and stage_name_safe(first_value(st,"label","name","status") or sid)}
    def details(self,aid):return self.normalize(self.get("/applications/"+str(numeric(aid))))
    def candidates(self,r):
        ref=r.get("atsCandidateId") or r.get("atsApplicationId")
        if ref:return [self.details(ref)]
        # Page all applications for this job, not a fuzzy-only search. Exact email is checked on detail.
        out=[];total=None;seen=set()
        for page in range(1,201):
            raw=self.get("/applications",{"jobId":numeric(self.job["id"]),"page":page})
            batch=array_of(raw,"applications","data")
            if not batch: return out
            for x in batch:
                aid=first_value(x,"id","applicationId")
                need(aid and string(aid) not in seen,"BambooHR page repeated or ID missing; review pagination.")
                seen.add(string(aid))
                detail=self.details(aid)
                if norm(r["email"]) in self.emails(detail):out.append(detail)
            if isinstance(raw,dict):
                pag=raw.get("pagination") or {}
                total=first_value(pag,"totalPages","lastPage") or first_value(raw,"totalPages","lastPage")
                if total is not None and page>=int(total):return out
            if len(batch)==0:return out
        raise RecoveryError("BambooHR application pagination limit exceeded.")
    def stage_list(self,j):
        return array_of(self.get("/statuses"),"statuses","data")
    def stage_safe(self,s): return string(s.get("id")) in self.allowed and stage_name_safe(first_value(s,"label","name","status"))
    def create_candidate(self,r,job,target):
        body,ct=multipart({"firstName":r["firstName"],"lastName":r["lastName"],"email":r["email"],"jobId":numeric(job)})
        self.change("POST","/application",body,content_type=ct)
        found=self.candidates(r);need(len(found)==1,"BambooHR new application not uniquely visible.")
        return string(found[0]["id"]),found[0]
    # BambooHR assigns a default status on create. Explicit stage recovery is existing records only.
    def move(self,aid,from_id,to_id):
        old=self.details(aid);need(self.active(old) and old["_stage"]==from_id and old["_job"]==string(self.job["id"]),"BambooHR status or job changed.")
        self.change("POST","/applications/"+str(numeric(aid))+"/status",{"status":numeric(to_id)})
        return self.details(aid)
    can_initial_stage=False

class SmartRecruiters(ScopedProvider):
    name="smartrecruiters";can_files=True;can_stages=True;can_move=True;can_initial_stage=False
    stages={"LEAD","NEW","IN-REVIEW","INTERVIEW"}
    def __init__(self,key,http=None):
        super().__init__("https://api.smartrecruiters.com",{"X-SmartToken":key,"Accept":"application/json"},http)
    def jobs(self,r):
        if not r.get("atsJobId"):return []
        j=self.get("/jobs/"+safe_id(r["atsJobId"]));need(isinstance(j,dict) and j.get("id"),"SmartRecruiters job response shape.")
        return [j] if string(j["id"])==r["atsJobId"] else []
    def job_open(self,j): return j.get("status") in {"SOURCING","INTERVIEW"}
    def listed(self,path,params=None):
        q=dict(params or {});out=[];tokens=set()
        for _ in range(200):
            d,h=self.request("GET",path,q);out.extend(array_of(d,"content","data"))
            if isinstance(d,list):return out
            next_id=d.get("nextPageId")
            if not next_id:
                link=next((v for k,v in h.items() if k.lower()=="link"),"")
                m=re.search(r'<([^>]+)>\s*;\s*rel="?next"?',link)
                if m: next_id=self.same_page(m[1],path).get("pageId")
            if not next_id:return out
            need(next_id not in tokens,"SmartRecruiters repeated pagination cursor.");tokens.add(next_id);q["pageId"]=next_id
        raise RecoveryError("SmartRecruiters pagination limit exceeded.")
    def detail(self,cid):
        cid=safe_id(cid);jid=safe_id(self.job["id"])
        person=self.get("/candidates/"+cid)
        app=self.get("/candidates/"+cid+"/jobs/"+jid)
        need(isinstance(person,dict) and string(person.get("id"))==cid and isinstance(app,dict),"SmartRecruiters candidate/application response shape.")
        status=app.get("status")
        if isinstance(status,dict):status=first_value(status,"value","name","status")
        # The job-specific read route scopes the candidacy.
        return {**app,"id":cid,"_candidate":cid,"_job":jid,"_emails":[person.get("email")],"_stage":string(status),"_active":status in self.stages}
    def candidates(self,r):
        ref=r.get("atsCandidateId") or r.get("atsApplicationId")
        if ref:return [self.detail(ref)]
        found=self.listed("/candidates",{"jobId":self.job["id"],"limit":100})
        out=[]
        for x in found:
            cid=string(x.get("id"));need(cid,"SmartRecruiters candidate ID missing.")
            c=self.detail(cid)
            if norm(r["email"]) in self.emails(c):out.append(c)
        return out
    def stage_list(self,j):return [{"id":x,"name":x} for x in sorted(self.stages)]
    def stage_safe(self,s):return s["id"] in self.stages
    def create_candidate(self,r,job,target):
        out=self.change("POST","/jobs/"+safe_id(job)+"/candidates",{"firstName":r["firstName"],"lastName":r["lastName"],"email":r["email"]})
        need(isinstance(out,dict) and out.get("id"),"SmartRecruiters candidate ID missing.")
        c=self.detail(out["id"]);return string(c["id"]),c
    def move(self,aid,from_id,to_id):
        old=self.detail(aid);need(self.active(old) and old["_stage"]==from_id,"SmartRecruiters status changed.")
        self.change("PUT","/candidates/"+safe_id(aid)+"/jobs/"+safe_id(self.job["id"])+"/status",{"status":to_id})
        return self.detail(aid)
    def file_list(self,cid,aid):
        path="/candidates/"+safe_id(cid)+"/jobs/"+safe_id(self.job["id"])+"/attachments"
        return [string(first_value(x,"fileName","filename","name")) for x in self.listed(path)]
    def add_file(self,cid,aid,r,name):
        body,ct=multipart({"attachmentType":"GENERIC_FILE"},"file",name,base64.b64decode(r["content"],validate=True))
        return self.change("POST","/candidates/"+safe_id(cid)+"/jobs/"+safe_id(self.job["id"])+"/attachments",body,content_type=ct)

class Teamtailor(Provider):
    name="teamtailor";can_stages=True;can_move=True
    def __init__(self,region,key,http=None):
        need(region in {"eu","na"},"Teamtailor region must be eu or na.")
        super().__init__(("https://api.na.teamtailor.com" if region=="na" else "https://api.teamtailor.com")+"/v1",
                         {"Authorization":"Token token="+key,"X-Api-Version":"20261106","Accept":"application/vnd.api+json"},http)
    def single(self,path,params=None):
        v=self.get(path,params);need(isinstance(v,dict) and isinstance(v.get("data"),dict),"Teamtailor single response shape.")
        return v["data"]
    def listed(self,path,params=None):
        rows=[];q=dict(params or {})
        for _ in range(200):
            d=self.get(path,q);rows.extend(array_of(d,"data"))
            n=d.get("links",{}).get("next")
            if not n:return rows
            q=self.same_page(n,path)
        raise RecoveryError("Teamtailor pagination limit exceeded.")
    def relation(self,d,key): 
        v=d.get("relationships",{}).get(key,{}).get("data")
        return string(v.get("id")) if isinstance(v,dict) else ""
    def resource(self,kind,attrs=None,rel=None,resource_id=None):
        d={"type":kind}
        if resource_id:d["id"]=string(resource_id)
        if attrs is not None:d["attributes"]=attrs
        if rel:d["relationships"]={k:{"data":{"type":t,"id":string(i)}} for k,(t,i) in rel.items()}
        return {"data":d}
    def write_resource(self,method,path,body):
        out=self.change(method,path,json.dumps(body).encode(),content_type="application/vnd.api+json")
        need(isinstance(out,dict) and isinstance(out.get("data"),dict),"Teamtailor write response missing resource.")
        return out["data"]
    def jobs(self,r):
        if not r.get("atsJobId"):return []
        j=self.single("/jobs/"+safe_id(r["atsJobId"]))
        return [{**j,"title":j.get("attributes",{}).get("title")}] if string(j.get("id"))==r["atsJobId"] else []
    def job_open(self,j):return j.get("attributes",{}).get("status") in {"open","unlisted"} and j.get("attributes",{}).get("human-status") in {"published","unlisted"}
    def normalize_person(self,c): return {**c,"_emails":[c.get("attributes",{}).get("email")]}
    def candidates(self,r):
        if r.get("atsCandidateId"): return [self.normalize_person(self.single("/candidates/"+safe_id(r["atsCandidateId"])))]
        # Email is unique; filter then exact-check vendor response. If unsupported, fail closed.
        return [self.normalize_person(x) for x in self.listed("/candidates",{"filter[email]":r["email"]}) if norm(x.get("attributes",{}).get("email"))==norm(r["email"])]
    def application(self,a,person_id=None):
        cid=self.relation(a,"candidate") or person_id
        jid=self.relation(a,"job")
        stage=self.relation(a,"stage")
        if not jid or not stage or not cid:
            # Direct related endpoints provide canonical relation IDs.
            prefix="/job-applications/"+safe_id(a["id"])
            cid=cid or string(self.single(prefix+"/candidate")["id"])
            jid=jid or string(self.single(prefix+"/job")["id"])
            stage=stage or string(self.single(prefix+"/stage")["id"])
        attrs=a.get("attributes",{})
        s=self.single("/stages/"+safe_id(stage))["attributes"]
        return {**a,"_candidate":cid,"_job":jid,"_stage":stage,"_active":not attrs.get("rejected-at") and not attrs.get("hired-at") and stage_name_safe(s.get("name")) and s.get("stage-type") in {"inbox","screening","interview"}}
    def applications(self,c):return [self.application(a,string(c["id"])) for a in self.listed("/candidates/"+safe_id(c["id"])+"/job-applications")]
    def stage_list(self,j):
        return [{**a["attributes"],"id":a["id"]} for a in self.listed("/jobs/"+safe_id(j["id"])+"/stages")]
    def stage_safe(self,s):return stage_name_safe(s.get("name")) and s.get("stage-type") in {"inbox","screening","interview"}
    def create_candidate(self,r,job,target):
        c=self.write_resource("POST","/candidates",self.resource("candidates",{"email":r["email"],"first-name":r["firstName"],"last-name":r["lastName"],"merge":False}))
        return string(c["id"]),None
    def create_application(self,cid,job,target):
        rel={"candidate":("candidates",cid),"job":("jobs",job)}
        if target:rel["stage"]=("stages",target)
        a=self.write_resource("POST","/job-applications",self.resource("job-applications",rel=rel))
        return self.application(self.single("/job-applications/"+safe_id(a["id"])),cid)
    def move(self,aid,from_id,to_id):
        p="/job-applications/"+safe_id(aid);old=self.application(self.single(p))
        need(old["_stage"]==from_id and old["_job"]==string(self.job["id"]) and self.active(old),"Teamtailor stage or job changed.")
        self.write_resource("PATCH",p,self.resource("job-applications",rel={"stage":("stages",to_id)},resource_id=aid))
        return self.application(self.single(p))

class ICIMS(Provider):
    name="icims";can_stages=True;can_move=True
    def __init__(self,customer,client,secret,folder,open_folders,initial,active,http=None):
        self.customer=numeric(customer);self.folder=safe_id(folder);self.open_folders=set(open_folders);self.initial=safe_id(initial);self.allowed=set(active)|{self.initial}
        need(self.open_folders and self.allowed,"Configure tenant-specific open job folders and active statuses.")
        http=http or HTTP()
        token,_=http("POST","https://login.icims.com/oauth/token",{"Content-Type":"application/x-www-form-urlencoded"},
                    urllib.parse.urlencode({"grant_type":"client_credentials","client_id":client,"client_secret":secret,"audience":os.getenv("ICIMS_OAUTH_AUDIENCE","https://api.icims.com/v1/")}).encode())
        need(isinstance(token,dict) and token.get("access_token"),"iCIMS token missing.")
        super().__init__(f"https://api.icims.com/customers/{self.customer}",{"Authorization":"Bearer "+token["access_token"],"Accept":"application/json"},http)
    def profile(self,kind,ref,fields):return self.get("/"+kind+"/"+str(numeric(ref)),{"fields":fields})
    def search(self,kind,filters,idfield):
        out=[];last=None
        for _ in range(100):
            query=[*filters,*([{"name":idfield,"value":[str(last)],"operator":">"}] if last else [])]
            d=self.get("/search/"+kind,{"staleness":0,"searchJson":json.dumps({"filters":query})})
            need(isinstance(d,dict) and isinstance(d.get("searchResults"),list) and not d.get("errors"),"iCIMS search failed or ambiguous.")
            batch=d["searchResults"];out.extend(batch)
            if len(batch)<1000:return out
            if kind=="applicantworkflows":raise Review("iCIMS workflow search exceeds a safe single page; identify manually.")
            new_last=numeric(batch[-1]["id"]);need(last is None or new_last>last,"iCIMS pagination stalled.");last=new_last
        raise RecoveryError("iCIMS search pagination limit exceeded.")
    def jobs(self,r):
        if r.get("atsJobId"):
            j=self.profile("jobs",r["atsJobId"],"jobtitle,jobnumber,jobid,folder");return [{**j,"title":j.get("jobtitle")}]
        if not r.get("atsId"):return []
        ids=self.search("jobs",[{"name":"job.jobid","value":[r["atsId"]],"operator":"="}],"job.id")
        return [{**j,"title":j.get("jobtitle")} for i in ids if (j:=self.profile("jobs",i["id"],"jobtitle,jobnumber,jobid,folder")).get("jobid")==r["atsId"]]
    def job_open(self,j):return string(j.get("folder",{}).get("id")) in self.open_folders
    def person(self,cid): 
        c=self.profile("people",cid,"firstname,lastname,email,folder")
        need(c.get("id"),"iCIMS person ID missing.")
        return {**c,"_emails":[c.get("email")]}
    def candidates(self,r):
        if r.get("atsCandidateId"):return [self.person(r["atsCandidateId"])]
        ids=self.search("people",[{"name":"person.email","value":[r["email"]],"operator":"="}],"person.id")
        return [self.person(x["id"]) for x in ids]
    def app(self,aid):
        a=self.profile("applicantworkflows",aid,"baseprofile,associatedprofile,status")
        sid=string(a.get("status",{}).get("id")); label=string(a.get("status",{}).get("value"))
        need(a.get("id") and sid and label,"iCIMS workflow identifiers missing.")
        return {**a,"_candidate":string(a.get("associatedprofile",{}).get("id")),"_job":string(a.get("baseprofile",{}).get("id")),"_stage":sid,
                "_active":sid in self.allowed and stage_name_safe(label)}
    def applications(self,c):
        ids=self.search("applicantworkflows",[{"name":"applicantworkflow.person.id","value":[string(c["id"])],"operator":"="},
                        {"name":"applicantworkflow.job.id","value":[string(self.job["id"])],"operator":"="}],"applicantworkflow.id")
        return [self.app(x["id"]) for x in ids]
    def stage_list(self,j):return [{"id":x,"name":"Administrator-confirmed active status"} for x in sorted(self.allowed)]
    def stage_safe(self,s):return s["id"] in self.allowed
    def default_stage(self,j):return self.initial
    def location_id(self,headers,kind):
        v=next((v for k,v in headers.items() if k.lower()=="location"),"")
        u=urllib.parse.urlparse(v)
        expected=urllib.parse.urlparse(self.base+"/"+kind+"/")
        need(u.scheme=="https" and u.netloc==expected.netloc and u.path.startswith(expected.path),"Invalid iCIMS creation Location.")
        return str(numeric(u.path.rstrip("/").rsplit("/",1)[1]))
    def create_candidate(self,r,job,target):
        _,h=self.request("POST","/people",body={"firstname":r["firstName"],"lastname":r["lastName"],"email":r["email"],"folder":{"id":self.folder}})
        return self.location_id(h,"people"),None
    def create_application(self,cid,job,target):
        _,h=self.request("POST","/applicantworkflows",body={"baseprofile":numeric(job),"associatedprofile":numeric(cid),"status":{"id":target or self.initial}})
        return self.app(self.location_id(h,"applicantworkflows"))
    def move(self,aid,from_id,to_id):
        old=self.app(aid);need(self.active(old) and old["_stage"]==from_id and old["_job"]==string(self.job["id"]) and to_id in self.allowed,"iCIMS workflow changed or destination not approved.")
        self.change("PATCH","/applicantworkflows/"+str(numeric(aid)),{"status":{"id":to_id}})
        return self.app(aid)

WD="urn:com.workday/bsvc"
SOAP="http://schemas.xmlsoap.org/soap/envelope/"
WSSE="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
ET.register_namespace("wd",WD)
ET.register_namespace("soapenv",SOAP)
ET.register_namespace("wsse",WSSE)
def wx(parent,name,value=None,**attrs):
    el=ET.SubElement(parent,"{"+WD+"}"+name,{"{"+WD+"}"+k:v for k,v in attrs.items()})
    if value is not None:el.text=string(value)
    return el
def wpath(path):return "/".join("wd:"+x for x in path.split("/"))
def wfind(el,path):return el.find(wpath(path),{"wd":WD})
def wlist(el,path):return el.findall(wpath(path),{"wd":WD})
def wtext(el,path):
    v=wfind(el,path)
    return string(v.text) if v is not None else ""
def wref(parent,name,value,kind="WID"):
    return wx(wx(parent,name),"ID",value,type=kind)
def wid(el,path,kind="WID"):
    return next((string(x.text) for x in wlist(el,path+"/ID") if x.get("{"+WD+"}type")==kind),"")
def wkind(value,other):
    return "WID" if re.fullmatch(r"[0-9a-fA-F]{32}",string(value)) else other

class Workday(Provider):
    name="workday";can_stages=True;can_move=False;can_attach_existing=False
    def __init__(self,host,tenant,user,password,open_ids,initial,active,category="",http=None):
        need(re.fullmatch(r"wd[0-9]+(?:-impl)?-services[0-9]+\.(?:myworkday|workday)\.com",host),"Workday host must be actual tenant SOAP service host.")
        self.tenant=safe_id(tenant);self.user=user if user.endswith("@"+tenant) else user+"@"+tenant
        self.password=password;self.initial=safe_id(initial);self.allowed=set(active)|{self.initial};self.open=set(open_ids)
        need(self.open and self.allowed,"Workday admin must confirm live open and active status IDs.")
        self.category=safe_id(category) if category else "";self.can_files=bool(self.category)
        super().__init__("https://"+host+"/ccx/service/"+tenant+"/Recruiting/v45.2",{},http)
    def soap(self,op,fill,add_only=False):
        envelope=ET.Element("{"+SOAP+"}Envelope");head=ET.SubElement(envelope,"{"+SOAP+"}Header")
        sec=ET.SubElement(head,"{"+WSSE+"}Security");token=ET.SubElement(sec,"{"+WSSE+"}UsernameToken")
        ET.SubElement(token,"{"+WSSE+"}Username").text=self.user
        ET.SubElement(token,"{"+WSSE+"}Password",{"Type":"http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"}).text=self.password
        body=ET.SubElement(envelope,"{"+SOAP+"}Body");req=wx(body,op+"_Request",version="v45.2")
        if add_only:req.set("{"+WD+"}Add_Only","true")
        fill(req)
        value,_=self.http("POST",self.base,{"Content-Type":"text/xml; charset=utf-8","SOAPAction":'""'},ET.tostring(envelope,encoding="utf-8",xml_declaration=True))
        need(isinstance(value,ET.Element),"Workday SOAP response missing XML.")
        response=value.find("{"+SOAP+"}Body/{"+WD+"}"+op+"_Response")
        need(response is not None,"Workday SOAP fault or unexpected response; review tenant permissions.")
        return response
    def pages(self,op,fill,element,group=None):
        out=[]
        for page in range(1,201):
            def request(req):
                fill(req);f=wx(req,"Response_Filter");wx(f,"Page",page);wx(f,"Count",100)
                if group:group(wx(req,"Response_Group"))
            response=self.soap(op,request)
            result=wfind(response,"Response_Results")
            need(result is not None,"Workday response pagination metadata missing.")
            total=wtext(result,"Total_Pages")
            need(total.isdigit(),"Workday total pages invalid.")
            out.extend(wlist(response,"Response_Data/"+element))
            if page>=int(total):return out
        raise RecoveryError("Workday page limit exceeded.")
    def jobs(self,r):
        value=r.get("atsJobId") or r.get("atsId")
        if not value:return []
        value=safe_id(value);kind=wkind(value,"Job_Requisition_ID")
        rows=self.pages("Get_Job_Requisitions",lambda req:wref(wx(req,"Request_References"),"Job_Requisition_Reference",value,kind),"Job_Requisition",
                  lambda g:(wx(g,"Include_Reference","true"),wx(g,"Include_Job_Requisition_Definition_Data","true")))
        out=[]
        for x in rows:
            ref=wid(x,"Job_Requisition_Reference");code=wid(x,"Job_Requisition_Reference","Job_Requisition_ID")
            if value not in {ref,code}:continue
            detail=x.find(".//{"+WD+"}Job_Requisition_Status_Reference")
            status=next((string(i.text) for i in list(detail) if i.get("{"+WD+"}type")=="Job_Requisition_Status_ID"),"") if detail is not None else ""
            title=x.find(".//{"+WD+"}Job_Posting_Title")
            available=x.find(".//{"+WD+"}Available_for_Recruiting");confidential=x.find(".//{"+WD+"}Confidential_Job_Requisition")
            out.append({"id":ref,"title":string(title.text) if title is not None else code,"status":status,"available":available is not None and available.text=="true","confidential":confidential is not None and confidential.text=="true"})
        return out
    def job_open(self,j):return bool(j.get("id")) and j.get("status") in self.open and j.get("available") is True and not j.get("confidential")
    def person(self,x):
        cid=wid(x,"Candidate_Reference");d=wfind(x,"Candidate_Data")
        need(cid and d is not None,"Workday candidate reference missing.")
        blocked=any(wtext(d,"Status_Data/"+k)=="true" for k in ("Do_Not_Hire","Withdrawn"))
        apps=[]
        for a in wlist(d,"Job_Application_Data"):
            jid=wid(a,"Job_Applied_To_Data/Job_Requisition_Reference")
            aid=wid(a,"Job_Application_Reference")
            stage=wid(a,"Job_Applied_To_Data/Stage_Reference","Recruiting_Stage_ID") or wid(a,"Job_Applied_To_Data/Stage_Reference")
            need(aid and jid and stage,"Workday application IDs missing.")
            apps.append({"id":aid,"_candidate":cid,"_job":jid,"_stage":stage,"_active":not blocked and stage in self.allowed and wfind(a,"Job_Applied_To_Data/Disposition_Reference") is None})
        return {"id":cid,"code":wid(x,"Candidate_Reference","Candidate_ID"),"_emails":[wtext(d,"Contact_Data/Email_Address")],"apps":apps}
    def candidates(self,r):
        value=r.get("atsCandidateId")
        def fill(req):
            if value:wref(wx(req,"Request_References"),"Candidate_Reference",safe_id(value),wkind(value,"Candidate_ID"))
            else:wx(wx(req,"Request_Criteria"),"Candidate_Email_Address",r["email"])
        return [self.person(x) for x in self.pages("Get_Candidates",fill,"Candidate",lambda g:(wx(g,"Include_Reference","true"),wx(g,"Exclude_All_Attachments","true")))]
    def candidate_matches(self,c,value):return value in {c["id"],c["code"]}
    def applications(self,c):return c["apps"]
    def stage_list(self,j):return [{"id":x,"name":"Administrator-confirmed active stage"} for x in sorted(self.allowed)]
    def stage_safe(self,s):return s["id"] in self.allowed
    def default_stage(self,j):return self.initial
    def create_candidate(self,r,job,target):
        def fill(req):
            d=wx(req,"Candidate_Data");n=wx(wx(wx(d,"Name_Data"),"Legal_Name"),"Name_Detail_Data")
            wx(n,"First_Name",r["firstName"]);wx(n,"Last_Name",r["lastName"])
            wx(wx(d,"Contact_Data"),"Email_Address",r["email"])
            a=wx(wx(d,"Job_Application_Data"),"Job_Applied_To_Data")
            wref(a,"Job_Requisition_Reference",job)
            wref(a,"Stage_Reference",target or self.initial,"Recruiting_Stage_ID")
        out=self.soap("Put_Candidate",fill,True);cid=wid(out,"Candidate_Reference")
        need(cid,"Workday did not return candidate WID.")
        people=self.candidates({**r,"atsCandidateId":cid});need(len(people)==1,"Workday candidate not uniquely visible.")
        apps=[a for a in people[0]["apps"] if a["_job"]==job]
        need(len(apps)==1,"Workday application not uniquely visible.")
        return cid,apps[0]
    def file_list(self,cid,aid):
        rows=self.pages("Get_Candidate_Attachments",lambda req:wref(wx(req,"Request_Criteria"),"Candidate_Reference",cid),"Candidate_Attachment")
        return [wtext(x,"Candidate_Attachment_Data/Attachment_Data/Filename") for x in rows]
    def add_file(self,cid,aid,r,name):
        def fill(req):
            wref(req,"Candidate_Reference",cid);d=wx(req,"Candidate_Attachment_Data");a=wx(d,"Attachment_Data")
            wx(a,"Filename",name);wx(a,"File_Content",r["content"]);wref(d,"Document_Category_Reference",self.category)
        return self.soap("Put_Candidate_Attachment",fill,True)

def expanded_credentials(profile):
    def cfg(name,secret=False):return required_config(name,name,secret)
    def ids(name):return configured_ids(cfg(name))
    if profile=="workable":return Workable(cfg("WORKABLE_SUBDOMAIN"),cfg("WORKABLE_TOKEN",True),cfg("WORKABLE_MEMBER_ID"))
    if profile=="lever":return Lever(cfg("LEVER_REGION"),cfg("LEVER_API_KEY",True),cfg("LEVER_ACTOR_ID"))
    if profile=="bamboohr":return BambooHR(cfg("BAMBOOHR_SUBDOMAIN"),cfg("BAMBOOHR_API_KEY",True),ids("BAMBOOHR_ACTIVE_STATUS_IDS"))
    if profile=="smartrecruiters":return SmartRecruiters(cfg("SMARTRECRUITERS_API_KEY",True))
    if profile=="teamtailor":return Teamtailor(cfg("TEAMTAILOR_REGION"),cfg("TEAMTAILOR_API_KEY",True))
    if profile=="icims":return ICIMS(cfg("ICIMS_CUSTOMER_ID"),cfg("ICIMS_CLIENT_ID"),cfg("ICIMS_CLIENT_SECRET",True),cfg("ICIMS_CANDIDATE_FOLDER_ID"),ids("ICIMS_OPEN_JOB_FOLDER_IDS"),cfg("ICIMS_INITIAL_STATUS_ID"),ids("ICIMS_ACTIVE_STATUS_IDS"))
    if profile=="workday":return Workday(cfg("WORKDAY_HOST"),cfg("WORKDAY_TENANT"),cfg("WORKDAY_USERNAME"),cfg("WORKDAY_PASSWORD",True),ids("WORKDAY_OPEN_STATUS_IDS"),cfg("WORKDAY_INITIAL_STAGE_ID"),ids("WORKDAY_ACTIVE_STAGE_IDS"),os.getenv("WORKDAY_ATTACHMENT_CATEGORY_WID",""))
    if profile=="successfactors":return SuccessFactors(cfg("SAP_API_HOST"),cfg("SAP_ACCESS_TOKEN",True),ids("SAP_OPEN_STATUS_IDS"),ids("SAP_ACTIVE_APPLICATION_STATUS_IDS"))
    if profile=="oracle":return Oracle(cfg("ORACLE_API_HOST"),cfg("ORACLE_ACCESS_TOKEN",True),ids("ORACLE_OPEN_PHASE_STATES"),ids("ORACLE_ACTIVE_PHASE_STATES"),os.getenv("ORACLE_ATTACHMENT_CATEGORY",""))
    raise RecoveryError("No verified direct API connector for this provider; use the export profile.")

class SuccessFactors(Provider):
    """Existing applications only. Never manufacture a candidate privacy consent or required application answer."""
    name="successfactors";can_create_application=False;can_stages=True;can_move=True
    def __init__(self,host,token,open_ids,active,http=None):
        need(re.fullmatch(r"api[a-z0-9-]*\.(?:successfactors\.com|successfactors\.eu|sapsf\.com|sapsf\.eu)",host),"Use the SAP OData API server, not a login URL.")
        self.open=set(open_ids);self.allowed={str(numeric(x)) for x in active};need(self.open and self.allowed,"Admin-approved requisition and application status IDs required.")
        super().__init__("https://"+host+"/odata/v2",{"Authorization":"Bearer "+token,"Accept":"application/json"},http)
    def oget(self,path,params=None):
        raw=self.get(path,{"$format":"json",**(params or {})});need(isinstance(raw,dict) and isinstance(raw.get("d"),dict),"SAP OData response shape.")
        return raw["d"]
    def listed(self,path,params=None):
        q=dict(params or {});out=[]
        for _ in range(200):
            d=self.oget(path,q);out.extend(array_of(d,"results"))
            if not d.get("__next"):return out
            q=self.same_page(d["__next"],path)
        raise RecoveryError("SAP OData pagination limit.")
    def one(self,entity,key,fields):return self.oget("/"+entity+"("+str(numeric(key))+"L)",{"$select":fields})
    def jobs(self,r):
        ref=r.get("atsJobId") or r.get("atsId")
        if not ref:return []
        j=self.one("JobRequisition",ref,"jobReqId,internalStatus")
        return [{**j,"id":string(j["jobReqId"]),"title":r.get("title")}] if string(j["jobReqId"])==string(ref) else []
    def job_open(self,j):return string(j.get("internalStatus")) in self.open
    def normalize_person(self,c):
        return {**c,"id":string(c["candidateId"]),"_emails":[c.get("primaryEmail")]}
    def candidates(self,r):
        if r.get("atsCandidateId"):
            return [self.normalize_person(self.one("Candidate",r["atsCandidateId"],"candidateId,primaryEmail"))]
        email=r["email"].replace("'","''")
        return [self.normalize_person(c) for c in self.listed("/Candidate",{"$filter":"primaryEmail eq '"+email+"'","$select":"candidateId,primaryEmail"}) if norm(c.get("primaryEmail"))==norm(r["email"])]
    fields="applicationId,candidateId,jobReqId,appStatusSetItemId,anonymizedFlag"
    def normalize_app(self,a):
        sid=string(a.get("appStatusSetItemId"));need(a.get("applicationId") and a.get("candidateId") and a.get("jobReqId") and sid,"SAP application identifiers missing.")
        return {**a,"id":string(a["applicationId"]),"_candidate":string(a["candidateId"]),"_job":string(a["jobReqId"]),"_stage":sid,"_active":str(a.get("anonymizedFlag"))=="0" and sid in self.allowed}
    def applications(self,c):
        return [self.normalize_app(a) for a in self.listed("/JobApplication",{"$filter":"candidateId eq "+str(numeric(c["id"]))+"L and jobReqId eq "+str(numeric(self.job["id"]))+"L","$select":self.fields})]
    def stage_list(self,j):return [{"id":s,"name":"Administrator-confirmed active application status"} for s in sorted(self.allowed)]
    def stage_safe(self,s):return s["id"] in self.allowed
    def move(self,aid,from_id,to_id):
        old=self.normalize_app(self.one("JobApplication",aid,self.fields))
        need(self.active(old) and old["_job"]==self.job["id"] and old["_stage"]==from_id and to_id in self.allowed,"SAP application state changed.")
        self.change("MERGE","/JobApplication("+str(numeric(aid))+"L)",{"appStatusSetItemId":to_id})
        return self.normalize_app(self.one("JobApplication",aid,self.fields))

def phase_state(value):
    pieces=string(value).split("-")
    need(len(pieces)==2,"Oracle stage ID must use PhaseId-StateId.")
    return str(numeric(pieces[0]))+"-"+str(numeric(pieces[1]))

class Oracle(Provider):
    """Existing application phase/state and file recovery. No private/internal application creation endpoint."""
    name="oracle";can_create_application=False;can_move=True;can_stages=True
    def __init__(self,host,token,open_ids,active,category="",http=None):
        need(re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.oraclecloud\.com",host),"Use the organization's Oracle Cloud HCM host.")
        self.open={phase_state(x) for x in open_ids};self.allowed={phase_state(x) for x in active}
        need(self.open and self.allowed,"Oracle administrator-confirmed open requisition and active application phase-state pairs required.")
        self.category=safe_id(category) if category else "";self.can_files=bool(self.category)
        super().__init__("https://"+host+"/hcmRestApi/resources/11.13.18.05",{"Authorization":"Bearer "+token,"Accept":"application/json"},http)
    def listed(self,path,params=None):
        q=dict(params or {});out=[]
        for page in range(200):
            d=self.get(path,{"limit":100,"offset":page*100,"onlyData":"true",**q})
            batch=array_of(d,"items");out.extend(batch)
            need(isinstance(d.get("hasMore"),bool),"Oracle pagination metadata missing.")
            if not d["hasMore"]:return out
            need(batch,"Oracle pagination stalled.")
        raise RecoveryError("Oracle pagination limit.")
    def jobs(self,r):
        if not r.get("atsJobId"):return []
        jid=str(numeric(r["atsJobId"]))
        rows=self.listed("/recruitingJobRequisitions",{"q":"RequisitionId="+jid,"fields":"RequisitionId,Title,PhaseId,StateId,PhaseName,StateName,CandidateSelectionProcessId"})
        return [{**j,"id":string(j["RequisitionId"]),"title":j["Title"]} for j in rows if string(j.get("RequisitionId"))==jid]
    def pair(self,row):return phase_state(string(row.get("PhaseId"))+"-"+string(row.get("StateId")))
    def job_open(self,j):return self.pair(j) in self.open and stage_name_safe(j.get("PhaseName")) and stage_name_safe(j.get("StateName"))
    def candidates(self,r):
        if not r.get("atsCandidateId") or not r.get("atsApplicationId"):raise Review("Oracle existing-only recovery requires CandidatePersonId and application ID from your ATS.")
        cid=str(numeric(r["atsCandidateId"]))
        rows=self.listed("/recruitingCandidates",{"q":"PersonId="+cid,"fields":"PersonId,Email,CandidateNumber"})
        return [{**x,"id":string(x["PersonId"]),"_emails":[x.get("Email")]} for x in rows if string(x.get("PersonId"))==cid]
    def normalize_app(self,a):
        stage=self.pair(a)
        need(a.get("JobApplicationId") and a.get("CandidatePersonId") and a.get("RequisitionId"),"Oracle application identifiers missing.")
        return {**a,"id":string(a["JobApplicationId"]),"_candidate":string(a["CandidatePersonId"]),"_job":string(a["RequisitionId"]),"_stage":stage,
                "_active":a.get("ConfirmedFlag") is True and a.get("DisqualifiedFlag") is False and stage in self.allowed and stage_name_safe(a.get("PhaseName")) and stage_name_safe(a.get("StateName")) and string(a.get("ProcessId"))==string(self.job.get("CandidateSelectionProcessId"))}
    fields="JobApplicationId,CandidatePersonId,RequisitionId,PhaseId,StateId,PhaseName,StateName,ConfirmedFlag,DisqualifiedFlag,ProcessId"
    def applications(self,c):
        return [self.normalize_app(a) for a in self.listed("/recruitingJobApplications",{"q":"CandidatePersonId="+str(numeric(c["id"]))+";RequisitionId="+str(numeric(self.job["id"])),"fields":self.fields})]
    def app(self,aid):return self.normalize_app(self.get("/recruitingJobApplications/"+str(numeric(aid)),{"fields":self.fields,"onlyData":"true"}))
    def stage_list(self,j):return [{"id":s,"name":"Administrator-confirmed active phase and state"} for s in sorted(self.allowed)]
    def stage_safe(self,s):return s["id"] in self.allowed
    def move(self,aid,from_id,to_id):
        old=self.app(aid);need(self.active(old) and old["_job"]==self.job["id"] and old["_stage"]==from_id and to_id in self.allowed,"Oracle application changed.")
        phase,state=map(int,phase_state(to_id).split("-"))
        self.change("POST","/recruitingJobApplications/"+str(numeric(aid))+"/action/move",json.dumps({"phaseId":phase,"stateId":state}).encode(),content_type="application/vnd.oracle.adf.action+json")
        return self.app(aid)
    def file_list(self,cid,aid):
        return [string(v.get("FileName")) for v in self.listed("/recruitingJobApplications/"+str(numeric(aid))+"/child/attachments",{"fields":"FileName"})]
    def add_file(self,cid,aid,r,name):
        return self.change("POST","/recruitingJobApplications/"+str(numeric(aid))+"/child/attachments",{"DatatypeCode":"FILE","FileName":name,"Title":name,"CategoryName":self.category,"FileContents":r["content"]})
