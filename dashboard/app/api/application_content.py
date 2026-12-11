"""Organization profile, narrative drafting, and application review APIs."""
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.api.auth import AuthenticatedUser
from app.db.database import get_db, get_worker_session_factory
from app.db.models import UserRole, GrantApplication, OrganizationProfile, ApplicationNarrative, ApplicationReview
from app.pipeline.audit import record_audit
from app.pipeline.rules import GateError, require

router=APIRouter(prefix="/applications",tags=["application-content"])
class StrictBody(BaseModel):
 model_config=ConfigDict(extra="forbid")
class ProfileBody(StrictBody):
 legal_name:str=Field(min_length=1,max_length=300)
 mission:str=Field(default="",max_length=10000)
 ein:str=Field(default="",max_length=20)
 address:dict=Field(default_factory=dict)
 contact:dict=Field(default_factory=dict)
 programs:list=Field(default_factory=list,max_length=100)
 standard_answers:dict=Field(default_factory=dict)
class NarrativeBody(StrictBody):
 sections:dict=Field(min_length=1)
class ReviewBody(StrictBody):
 decision:str=Field(pattern="^(changes_requested|approved)$")
 comments:str|None=Field(default=None,max_length=10000)
def worker():
 try:return get_worker_session_factory()()
 except (RuntimeError,ValueError) as e:raise HTTPException(503,"Write access is not configured.") from e
def need(db,user,role,action):
 try:
  actual=db.scalar(select(UserRole.role).where(UserRole.user_id==uuid.UUID(user["id"]))) or "viewer"
  require(actual,role,action)
 except (GateError,ValueError,KeyError) as e:raise HTTPException(403,"Insufficient permissions.") from e
def get_app(db,aid):
 a=db.get(GrantApplication,aid)
 if a is None:raise HTTPException(404,"Application not found.")
 return a
@router.get("/organization-profile")
def read_profile(user:AuthenticatedUser,db:Session=Depends(get_db)):
 p=db.get(OrganizationProfile,1)
 if p is None:return {"legal_name":"","mission":"","ein":"","address":{},"contact":{},"programs":[],"standard_answers":{}}
 return {k:getattr(p,k) for k in ("legal_name","mission","ein","address","contact","programs","standard_answers")}
@router.put("/organization-profile")
def save_profile(body:ProfileBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"admin","manage the organization profile")
  p=db.get(OrganizationProfile,1)
  before=None if p is None else {"legal_name":p.legal_name,"mission":p.mission}
  if p is None:p=OrganizationProfile(id=1);db.add(p)
  for k,v in body.model_dump().items():setattr(p,k,v)
  p.updated_by=uuid.UUID(user["id"]);p.updated_at=datetime.now(timezone.utc)
  record_audit(db,entity_type="organization_profile",entity_id=1,action="updated",actor=user,before=before,after={"legal_name":p.legal_name,"mission":p.mission})
  db.commit()
  return {"saved":True}
@router.get("/{application_id}/narratives")
def list_narratives(application_id:int,user:AuthenticatedUser,db:Session=Depends(get_db)):
 get_app(db,application_id)
 rows=db.scalars(select(ApplicationNarrative).where(ApplicationNarrative.application_id==application_id).order_by(ApplicationNarrative.version.desc())).all()
 return {"items":[{"id":x.id,"version":x.version,"sections":x.sections,"created_at":x.created_at} for x in rows]}
@router.put("/{application_id}/narratives")
def save_narrative(application_id:int,body:NarrativeBody,user:AuthenticatedUser):
 if len(str(body.sections))>100000:raise HTTPException(413,"Narrative is too large.")
 with worker() as db:
  need(db,user,"grant_writer","edit application narratives");get_app(db,application_id)
  version=(db.scalar(select(func.max(ApplicationNarrative.version)).where(ApplicationNarrative.application_id==application_id)) or 0)+1
  n=ApplicationNarrative(application_id=application_id,sections=body.sections,version=version,created_by=uuid.UUID(user["id"]))
  db.add(n);db.flush()
  record_audit(db,entity_type="application_narrative",entity_id=n.id,action="version_created",actor=user,before=None,after={"application_id":application_id,"version":version})
  db.commit()
  return {"id":n.id,"version":version}
@router.get("/{application_id}/review")
def review_history(application_id:int,user:AuthenticatedUser,db:Session=Depends(get_db)):
 get_app(db,application_id)
 rows=db.scalars(select(ApplicationReview).where(ApplicationReview.application_id==application_id).order_by(ApplicationReview.created_at.desc())).all()
 return {"items":[{"id":x.id,"decision":x.decision,"comments":x.comments,"reviewer_id":str(x.reviewer_id),"created_at":x.created_at} for x in rows]}
@router.post("/{application_id}/review",status_code=201)
def submit_review(application_id:int,body:ReviewBody,user:AuthenticatedUser):
 with worker() as db:
  need(db,user,"admin","review and approve applications")
  a=get_app(db,application_id)
  if a.draft_status!="internal_review":raise HTTPException(409,"Application must be in Internal review before a decision.")
  if a.created_by and str(a.created_by)==user["id"]:raise HTTPException(403,"The application creator cannot approve their own application.")
  r=ApplicationReview(application_id=application_id,reviewer_id=uuid.UUID(user["id"]),decision=body.decision,comments=body.comments)
  db.add(r);db.flush()
  record_audit(db,entity_type="application_review",entity_id=r.id,action=body.decision,actor=user,before=None,after={"application_id":application_id,"decision":body.decision})
  db.commit()
  return {"id":r.id,"decision":r.decision}
