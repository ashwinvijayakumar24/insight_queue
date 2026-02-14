# SQLAlchemy database models
from sqlalchemy import Column, String, DateTime, Integer, JSON, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime
import uuid

Base = declarative_base()


class JobModel(Base):
    """
    SQLAlchemy model for jobs table.
    
    Schema:
    - id: UUID primary key (auto-generated)
    - payload_hash: SHA256 hash of payload (for caching)
    - job_type: Type of job (e.g., "summarize")
    - payload_data: JSONB column storing the full payload
    - status: One of PENDING, PROCESSING, COMPLETED, FAILED
    - result: JSONB column storing job result (nullable)
    - retry_count: Number of retry attempts (default 0)
    - created_at: Timestamp when job was created
    - updated_at: Timestamp when job was last updated
    - completed_at: Timestamp when job completed (nullable)
    """
    __tablename__ = "jobs"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    payload_hash = Column(String(64), nullable=False, index=True)
    job_type = Column(String(50), nullable=False)
    payload_data = Column(JSONB, nullable=False)
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    result = Column(JSONB, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Indexes for common queries
    __table_args__ = (
        Index('idx_jobs_status', 'status'),
        Index('idx_jobs_created_at', 'created_at'),
        Index('idx_jobs_payload_hash', 'payload_hash'),
    )