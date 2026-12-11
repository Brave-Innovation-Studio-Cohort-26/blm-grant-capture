"""Persistence models for the grant application workspace."""
from __future__ import annotations
import uuid
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Numeric, Text, Integer, JSON, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class ApplicationDocument(Base):
 __tablename__="application_documents"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
 application_id: Mapped[int]=mapped_column(BigInteger,ForeignKey("grants.grant_applications.id",ondelete="CASCADE"),nullable=False)
 filename: Mapped[str]=mapped_column(Text,nullable=False); object_key: Mapped[str]=mapped_column(Text,nullable=False,unique=True)
 content_type: Mapped[str]=mapped_column(Text,nullable=False); size_bytes: Mapped[int]=mapped_column(BigInteger,nullable=False)
 category: Mapped[str]=mapped_column(Text,nullable=False,server_default=text("'supporting'"))
 version: Mapped[int]=mapped_column(Integer,nullable=False,server_default=text("1"))
 uploaded_by: Mapped[uuid.UUID|None]=mapped_column(Uuid); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))

class ApplicationBudget(Base):
 __tablename__="application_budgets"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
 application_id: Mapped[int]=mapped_column(BigInteger,ForeignKey("grants.grant_applications.id",ondelete="CASCADE"),nullable=False)
 version: Mapped[int]=mapped_column(Integer,nullable=False); line_items: Mapped[list]=mapped_column(JSON,nullable=False,default=list)
 narrative: Mapped[str|None]=mapped_column(Text); requested_total: Mapped[Decimal]=mapped_column(Numeric(12,2),nullable=False)
 created_by: Mapped[uuid.UUID|None]=mapped_column(Uuid); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))

class ApplicationSubmission(Base):
 __tablename__="application_submissions"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
 application_id: Mapped[int]=mapped_column(BigInteger,ForeignKey("grants.grant_applications.id",ondelete="CASCADE"),nullable=False)
 channel: Mapped[str]=mapped_column(Text,nullable=False); destination: Mapped[str]=mapped_column(Text,nullable=False)
 submitted_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False)
 confirmation_reference: Mapped[str|None]=mapped_column(Text)
 evidence_document_id: Mapped[int|None]=mapped_column(BigInteger,ForeignKey("grants.application_documents.id"))
 package_document_id: Mapped[int|None]=mapped_column(BigInteger,ForeignKey("grants.application_documents.id"))
 submitted_by: Mapped[uuid.UUID|None]=mapped_column(Uuid); notes: Mapped[str|None]=mapped_column(Text)
 created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))

class ApplicationCorrespondence(Base):
 __tablename__="application_correspondence"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
 application_id: Mapped[int]=mapped_column(BigInteger,ForeignKey("grants.grant_applications.id",ondelete="CASCADE"),nullable=False)
 direction: Mapped[str]=mapped_column(Text,nullable=False); channel: Mapped[str]=mapped_column(Text,nullable=False)
 contact: Mapped[str|None]=mapped_column(Text); subject: Mapped[str|None]=mapped_column(Text); summary: Mapped[str]=mapped_column(Text,nullable=False)
 occurred_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))
 follow_up_due: Mapped[date|None]=mapped_column(Date); follow_up_owner: Mapped[uuid.UUID|None]=mapped_column(Uuid)
 completed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True)); created_by: Mapped[uuid.UUID|None]=mapped_column(Uuid)
 created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))

class GrantObligation(Base):
 __tablename__="grant_obligations"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
 application_id: Mapped[int]=mapped_column(BigInteger,ForeignKey("grants.grant_applications.id",ondelete="CASCADE"),nullable=False)
 title: Mapped[str]=mapped_column(Text,nullable=False); description: Mapped[str|None]=mapped_column(Text)
 obligation_type: Mapped[str]=mapped_column(Text,nullable=False,server_default=text("'report'"))
 due_date: Mapped[date|None]=mapped_column(Date); owner_id: Mapped[uuid.UUID|None]=mapped_column(Uuid)
 status: Mapped[str]=mapped_column(Text,nullable=False,server_default=text("'pending'"))
 evidence_document_id: Mapped[int|None]=mapped_column(BigInteger,ForeignKey("grants.application_documents.id"))
 completed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True)); created_by: Mapped[uuid.UUID|None]=mapped_column(Uuid)
 created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))
 updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))


class OrganizationProfile(Base):
 __tablename__="organization_profiles"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(Integer,primary_key=True,server_default=text("1"))
 legal_name: Mapped[str]=mapped_column(Text,nullable=False,default="")
 mission: Mapped[str]=mapped_column(Text,nullable=False,default="")
 ein: Mapped[str]=mapped_column(Text,nullable=False,default="")
 address: Mapped[dict]=mapped_column(JSON,nullable=False,default=dict)
 contact: Mapped[dict]=mapped_column(JSON,nullable=False,default=dict)
 programs: Mapped[list]=mapped_column(JSON,nullable=False,default=list)
 standard_answers: Mapped[dict]=mapped_column(JSON,nullable=False,default=dict)
 updated_by: Mapped[uuid.UUID|None]=mapped_column(Uuid)
 updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))

class ApplicationNarrative(Base):
 __tablename__="application_narratives"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
 application_id: Mapped[int]=mapped_column(BigInteger,ForeignKey("grants.grant_applications.id",ondelete="CASCADE"),nullable=False)
 sections: Mapped[dict]=mapped_column(JSON,nullable=False,default=dict)
 version: Mapped[int]=mapped_column(Integer,nullable=False)
 created_by: Mapped[uuid.UUID|None]=mapped_column(Uuid)
 created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))

class ApplicationReview(Base):
 __tablename__="application_reviews"; __table_args__={"schema":"grants"}
 id: Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
 application_id: Mapped[int]=mapped_column(BigInteger,ForeignKey("grants.grant_applications.id",ondelete="CASCADE"),nullable=False)
 reviewer_id: Mapped[uuid.UUID]=mapped_column(Uuid,nullable=False)
 decision: Mapped[str]=mapped_column(Text,nullable=False)
 comments: Mapped[str|None]=mapped_column(Text)
 created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=text("now()"))
