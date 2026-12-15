"""Application workspace API."""
from __future__ import annotations
import io,json,uuid,zipfile
from datetime import date,datetime,timezone
from decimal import Decimal,InvalidOperation
from pathlib import PurePosixPath
from urllib.parse import urlsplit, quote
from fastapi import APIRouter,Depends,File,Form,HTTPException,UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,ConfigDict,Field,field_validator
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from app.api.auth import AuthenticatedUser
from app.db.database import get_db,get_worker_session_factory
from app.db.models import UserRole,GrantApplication,ApplicationDocument,ApplicationBudget,ApplicationSubmission,ApplicationCorrespondence,GrantObligation
from app.ingestion.storage import get_storage
from app.pipeline.audit import record_audit
from app.pipeline.rules import GateError,require
router=APIRouter(prefix="/applications",tags=["application-workspace"])
MAX_FILE=15*1024*1024
ALLOWED={".pdf",".docx",".doc",".xlsx",".xls",".csv",".txt",".png",".jpg",".jpeg"}

UPLOAD_TYPES={
 ".pdf":"application/pdf",
 ".docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document",
 ".doc":"application/msword",
 ".xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
 ".xls":"application/vnd.ms-excel",
 ".csv":"text/csv",
 ".txt":"text/plain",
 ".png":"image/png",
 ".jpg":"image/jpeg",
 ".jpeg":"image/jpeg",
}
def validate_upload(filename:str,data:bytes)->str:
 """Validate file bytes against the claimed extension; client MIME is never trusted."""
 suffix=PurePosixPath(filename).suffix.lower()
 if suffix not in UPLOAD_TYPES:raise HTTPException(415,"Unsupported document type.")
 if suffix==".pdf":
  valid=data.startswith(b"%PDF-")
 elif suffix==".png":
  valid=data.startswith(b"\x89PNG\r\n\x1a\n")
 elif suffix in {".jpg",".jpeg"}:
  valid=data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9")
 elif suffix in {".doc",".xls"}:
  valid=data.startswith(bytes.fromhex("D0CF11E0A1B11AE1"))
 elif suffix in {".docx",".xlsx"}:
  try:
   with zipfile.ZipFile(io.BytesIO(data)) as archive:
    names=set(archive.namelist())
    valid=("[Content_Types].xml" in names and
      ("word/document.xml" in names if suffix==".docx" else "xl/workbook.xml" in names))
  except (zipfile.BadZipFile, OSError):
   valid=False
 else:
  try:
   decoded=data.decode("utf-8-sig")
   valid="\x00" not in decoded and all(ord(ch)>=32 or ch in "\r\n\t" for ch in decoded)
  except UnicodeDecodeError:
   valid=False
 if not valid:raise HTTPException(415,"File contents do not match the supported file type.")
 return UPLOAD_TYPES[suffix]
class Body(BaseModel):
 model_config=ConfigDict(extra="forbid")
class PortalBody(Body):
 portal_url:str=Field(min_length=8,max_length=2048)
 @field_validator("portal_url")
 @classmethod
 def validate_portal_url(cls,value):
  parsed=urlsplit(value.strip())
  if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
   raise ValueError("Funder portal must be a valid HTTPS URL without embedded credentials.")
  return value.strip()
class BudgetBody(Body):
 line_items:list[dict]=Field(max_length=100)
 narrative:str|None=Field(default=None,max_length=20000)
class SubmissionBody(Body):
 channel:str=Field(pattern="^(portal|email|other)$")
 destination:str=Field(min_length=1,max_length=1000)
 submitted_at:datetime
 confirmation_reference:str|None=Field(default=None,max_length=500)
 attests_submitted:bool
 evidence_document_id:int|None=None
 package_document_id:int|None=None
 notes:str|None=Field(default=None,max_length=4000)
class CorrespondenceBody(Body):
 direction:str=Field(pattern="^(incoming|outgoing)$")
 channel:str=Field(min_length=1,max_length=80)
 contact:str|None=None
 subject:str|None=None
 summary:str=Field(min_length=1,max_length=10000)
 occurred_at:datetime|None=None
 follow_up_due:date|None=None
 follow_up_owner:uuid.UUID|None=None
class ObligationBody(Body):
 title:str=Field(min_length=1,max_length=300)
 description:str|None=None
 obligation_type:str=Field(default="report",max_length=80)
 due_date:date|None=None
 owner_id:uuid.UUID|None=None
 status:str=Field(default="pending",pattern="^(pending|in_progress|submitted|accepted|overdue|waived)$")
 evidence_document_id:int|None=None
def worker():
 try:return get_worker_session_factory()()
 except (RuntimeError,ValueError) as e:raise HTTPException(503,"Write access is not configured.") from e
def need(db,user,minimum="contributor"):
 try:
  r=db.scalar(select(UserRole.role).where(UserRole.user_id==uuid.UUID(user["id"]))) or "viewer"
  require(r,minimum,"manage application workspace")
 except (GateError,ValueError,KeyError) as e:raise HTTPException(403,"Insufficient application permissions.") from e
def appget(db,aid):
 a=db.get(GrantApplication,aid)
 if a is None:raise HTTPException(404,"Application not found.")
 return a
def docget(db,aid,did):
 d=db.get(ApplicationDocument,did)
 if d is None or d.application_id!=aid:raise HTTPException(404,"Application document not found.")
 return d
def audit(db,entity,eid,action,user,before,after):
 record_audit(db,entity_type=entity,entity_id=eid,action=action,actor=user,before=before,after=after)
@router.get("/{application_id}/workspace")
def workspace(application_id:int,user:AuthenticatedUser,db:Session=Depends(get_db)):
 need(db,user,"grant_writer");appget(db,application_id)
 def rows(model):return db.scalars(select(model).where(model.application_id==application_id)).all()
 docs=rows(ApplicationDocument);budgets=rows(ApplicationBudget);subs=rows(ApplicationSubmission);corr=rows(ApplicationCorrespondence);obs=rows(GrantObligation)
 return {"documents":[{"id":d.id,"filename":d.filename,"content_type":d.content_type,"size_bytes":d.size_bytes,"category":d.category,"version":d.version,"created_at":d.created_at} for d in docs],
 "budgets":[{"id":b.id,"version":b.version,"line_items":b.line_items,"narrative":b.narrative,"requested_total":b.requested_total} for b in budgets],
 "submissions":[{"id":s.id,"channel":s.channel,"destination":s.destination,"submitted_at":s.submitted_at,"confirmation_reference":s.confirmation_reference,"evidence_document_id":s.evidence_document_id,"package_document_id":s.package_document_id} for s in subs],
 "correspondence":[{"id":c.id,"direction":c.direction,"channel":c.channel,"contact":c.contact,"subject":c.subject,"summary":c.summary,"occurred_at":c.occurred_at,"follow_up_due":c.follow_up_due,"follow_up_owner":c.follow_up_owner} for c in corr],
 "portal_url":appget(db,application_id).portal_url,
 "portal_url_source":appget(db,application_id).portal_url_source,
 "obligations":[{"id":o.id,"title":o.title,"description":o.description,"due_date":o.due_date,"owner_id":o.owner_id,"status":o.status,"evidence_document_id":o.evidence_document_id} for o in obs]}
@router.post("/{application_id}/documents",status_code=201)
async def upload_document(application_id:int,user:AuthenticatedUser,file:UploadFile=File(...),category:str=Form("supporting")):
 with worker() as db:
  need(db,user,"grant_writer");appget(db,application_id)
  name=PurePosixPath((file.filename or "upload").replace("\\","/")).name
  if PurePosixPath(name).suffix.lower() not in ALLOWED:raise HTTPException(415,"Unsupported document type.")
  data=await file.read(MAX_FILE+1)
  if not data or len(data)>MAX_FILE:raise HTTPException(413,"File must be between 1 byte and 15 MiB.")
  if category not in {"supporting","budget","letter","evidence","submission_receipt"}:raise HTTPException(422,"Unsupported document category.")
  key=f"applications/{application_id}/{uuid.uuid4().hex}/{name}"
  detected_type=validate_upload(name,data)
  try:get_storage().put(key,data,detected_type)
  except Exception as e:raise HTTPException(502,"Document storage upload failed.") from e
  d=ApplicationDocument(application_id=application_id,filename=name,object_key=key,content_type=detected_type,size_bytes=len(data),category=category[:80],uploaded_by=uuid.UUID(user["id"]))
  db.add(d);db.flush();audit(db,"application_document",d.id,"upload",user,None,{"filename":name,"size_bytes":len(data)});db.commit()
  return {"id":d.id,"filename":name,"size_bytes":len(data),"category":d.category}
@router.get("/{application_id}/documents/{document_id}/download")
def download_document(application_id:int,document_id:int,user:AuthenticatedUser,db:Session=Depends(get_db)):
 need(db,user,"grant_writer");d=docget(db,application_id,document_id)
 try:data=get_storage().get(d.object_key)
 except Exception as e:raise HTTPException(502,"Document download failed.") from e
 safe_name=PurePosixPath(d.filename.replace("\r","").replace("\n","")).name.replace("\r","").replace("\n","") or "download"
 return StreamingResponse(io.BytesIO(data),media_type=d.content_type,headers={"Content-Disposition":"attachment; filename*=UTF-8''"+quote(safe_name),"X-Content-Type-Options":"nosniff","Cache-Control":"private, no-store"})
@router.put("/{application_id}/budget")
def save_budget(application_id:int,body:BudgetBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");a=appget(db,application_id);total=Decimal("0")
  for item in body.line_items:
   if set(item)-{"category","description","amount"}:raise HTTPException(422,"Invalid budget line fields.")
   try:v=Decimal(str(item["amount"]))
   except (KeyError,InvalidOperation):raise HTTPException(422,"Every budget line requires a valid amount.")
   if not v.is_finite() or v<0 or v.quantize(Decimal(".01"))!=v:raise HTTPException(422,"Budget amounts must be non-negative currency values with at most two decimals.")
   total+=v
  if total>Decimal("9999999999.99"):raise HTTPException(422,"Budget total exceeds supported amount.")
  version=(db.scalar(select(func.max(ApplicationBudget.version)).where(ApplicationBudget.application_id==a.id)) or 0)+1
  b=ApplicationBudget(application_id=a.id,version=version,line_items=body.line_items,narrative=body.narrative,requested_total=total,created_by=uuid.UUID(user["id"]))
  db.add(b);db.flush();a.requested_amount=total;a.updated_at=datetime.now(timezone.utc)
  audit(db,"application_budget",b.id,"version_created",user,None,{"version":version,"requested_total":str(total)});db.commit()
  return {"id":b.id,"version":version,"requested_total":total}
@router.post("/{application_id}/package")
def make_package(application_id:int,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");a=appget(db,application_id)
  b=db.scalar(select(ApplicationBudget).where(ApplicationBudget.application_id==a.id).order_by(ApplicationBudget.version.desc()))
  docs=db.scalars(select(ApplicationDocument).where(ApplicationDocument.application_id==a.id,ApplicationDocument.category!="submission_package")).all()
  manifest={"application_id":a.id,"opportunity_id":a.opportunity_id,"cycle":a.application_cycle,"generated_at":datetime.now(timezone.utc).isoformat(),"budget_version":b.version if b else None}
  out=io.BytesIO()
  with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
   z.writestr("manifest.json",json.dumps(manifest,indent=2))
   if b:z.writestr("budget.json",json.dumps({"line_items":b.line_items,"narrative":b.narrative,"total":str(b.requested_total)},indent=2))
   for d in docs:
    try:z.writestr(f"documents/{d.id}-{PurePosixPath(d.filename).name}",get_storage().get(d.object_key))
    except Exception as e:raise HTTPException(502,f"Could not package document {d.id}.") from e
  data=out.getvalue();key=f"applications/{a.id}/packages/{uuid.uuid4().hex}/application-{a.id}.zip"
  try:get_storage().put(key,data,"application/zip")
  except Exception as e:raise HTTPException(502,"Package storage failed.") from e
  d=ApplicationDocument(application_id=a.id,filename=f"application-{a.id}-cycle-{a.application_cycle}.zip",object_key=key,content_type="application/zip",size_bytes=len(data),category="submission_package",uploaded_by=uuid.UUID(user["id"]))
  db.add(d);db.flush();audit(db,"application_package",d.id,"generated",user,None,manifest);db.commit()
  return {"document_id":d.id,"filename":d.filename,"size_bytes":d.size_bytes,"manifest":manifest}
@router.post("/{application_id}/submissions",status_code=201)
def record_submission(application_id:int,body:SubmissionBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");a=appget(db,application_id)
  if body.submitted_at.tzinfo is None or body.submitted_at>datetime.now(timezone.utc):raise HTTPException(422,"Submission timestamp must be timezone-aware and not in the future.")
  if a.draft_status!="ready_to_submit":raise HTTPException(409,"Application must be ready to submit.")
  if not body.attests_submitted:raise HTTPException(422,"Confirm that the application was actually sent to the funder.")
  if not body.evidence_document_id and not body.confirmation_reference:raise HTTPException(422,"Provide a confirmation reference or upload submission evidence.")
  for did in (body.evidence_document_id,body.package_document_id):
   if did:docget(db,a.id,did)
  s=ApplicationSubmission(application_id=a.id,channel=body.channel,destination=body.destination,submitted_at=body.submitted_at,confirmation_reference=body.confirmation_reference,evidence_document_id=body.evidence_document_id,package_document_id=body.package_document_id,submitted_by=uuid.UUID(user["id"]),notes=body.notes)
  db.add(s);db.flush();before={"draft_status":a.draft_status,"submitted_at":a.submitted_at};a.draft_status="submitted";a.submitted_at=body.submitted_at.date()
  audit(db,"application_submission",s.id,"submission_recorded",user,None,{"application_id":a.id,"channel":s.channel,"destination":s.destination,"submitted_at":s.submitted_at.isoformat(),"confirmation_reference":s.confirmation_reference})
  audit(db,"application",a.id,"submitted",user,before,{"draft_status":"submitted","submitted_at":a.submitted_at});db.commit()
  return {"id":s.id,"draft_status":a.draft_status,"submitted_at":a.submitted_at}
@router.post("/{application_id}/correspondence",status_code=201)
def add_correspondence(application_id:int,body:CorrespondenceBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");appget(db,application_id)
  c=ApplicationCorrespondence(application_id=application_id,direction=body.direction,channel=body.channel,contact=body.contact,subject=body.subject,summary=body.summary,occurred_at=body.occurred_at or datetime.now(timezone.utc),follow_up_due=body.follow_up_due,follow_up_owner=body.follow_up_owner,created_by=uuid.UUID(user["id"]))
  db.add(c);db.flush();audit(db,"application_correspondence",c.id,"created",user,None,{"application_id":application_id,"direction":c.direction,"follow_up_due":c.follow_up_due});db.commit()
  return {"id":c.id,"follow_up_due":c.follow_up_due}
@router.post("/{application_id}/obligations",status_code=201)
def add_obligation(application_id:int,body:ObligationBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");a=appget(db,application_id)
  if a.outcome!="approved":raise HTTPException(409,"Obligations require an awarded application.")
  if body.evidence_document_id:docget(db,a.id,body.evidence_document_id)
  o=GrantObligation(application_id=a.id,title=body.title,description=body.description,obligation_type=body.obligation_type,due_date=body.due_date,owner_id=body.owner_id,status=body.status,evidence_document_id=body.evidence_document_id,created_by=uuid.UUID(user["id"]))
  db.add(o);db.flush();audit(db,"grant_obligation",o.id,"created",user,None,{"application_id":a.id,"title":o.title,"due_date":o.due_date});db.commit()
  return {"id":o.id,"title":o.title,"status":o.status,"due_date":o.due_date}
@router.patch("/{application_id}/obligations/{obligation_id}")
def update_obligation(application_id:int,obligation_id:int,body:ObligationBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");o=db.get(GrantObligation,obligation_id)
  if o is None or o.application_id!=application_id:raise HTTPException(404,"Obligation not found.")
  if body.evidence_document_id:docget(db,application_id,body.evidence_document_id)
  before={"title":o.title,"status":o.status,"due_date":o.due_date}
  for k,v in body.model_dump().items():setattr(o,k,v)
  o.completed_at=datetime.now(timezone.utc) if o.status in ("submitted","accepted","waived") else None;o.updated_at=datetime.now(timezone.utc)
  audit(db,"grant_obligation",o.id,"updated",user,before,{"title":o.title,"status":o.status,"due_date":o.due_date});db.commit()
  return {"id":o.id,"status":o.status,"completed_at":o.completed_at}

@router.delete("/{application_id}/documents/{document_id}",status_code=204)
def delete_document(application_id:int,document_id:int,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");d=docget(db,application_id,document_id)
  referenced=db.scalar(select(func.count()).select_from(ApplicationSubmission).where((ApplicationSubmission.evidence_document_id==d.id)|(ApplicationSubmission.package_document_id==d.id))) or 0
  referenced+=db.scalar(select(func.count()).select_from(GrantObligation).where(GrantObligation.evidence_document_id==d.id)) or 0
  if referenced:raise HTTPException(409,"This document is retained as submission or award evidence and cannot be deleted.")
  try:
   storage=get_storage();storage.client.delete_object(Bucket=storage.bucket,Key=d.object_key)
  except Exception as e:raise HTTPException(502,"Document storage deletion failed.") from e
  audit(db,"application_document",d.id,"delete",user,{"filename":d.filename},None)
  db.delete(d);db.commit()

@router.patch("/{application_id}/portal")
def save_portal(application_id:int,body:PortalBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"grant_writer");a=appget(db,application_id)
  parsed=urlsplit(body.portal_url.strip())
  if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
   raise HTTPException(422,"Funder portal must be a valid HTTPS URL without embedded credentials.")
  previous=a.portal_url;a.portal_url=body.portal_url.strip();a.portal_url_source="manual";a.updated_at=datetime.now(timezone.utc)
  audit(db,"application",a.id,"portal_url_updated",user,{"portal_url":previous},{"portal_url":a.portal_url});db.commit()
  return {"portal_url":a.portal_url}
