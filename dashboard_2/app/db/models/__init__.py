"""Database model registry."""

from app.db.models.document import Document
from app.db.models.ingestion_run import IngestionRun
from app.db.models.opportunity import Opportunity
from app.db.models.requirement import Requirement

__all__ = ["Document", "IngestionRun", "Opportunity", "Requirement"]
