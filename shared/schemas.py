# Pydantic schemas for data validation
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    """Job status enum matching database values"""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class JobCreate(BaseModel):
    """Request schema for POST /tasks"""
    type: str = Field(..., description="Job type (e.g., 'summarize')")
    data: Dict[str, Any] = Field(..., description="Job payload data")
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "summarize",
                "data": {"text": "Long text to summarize..."}
            }
        }


class JobResponse(BaseModel):
    """Response schema for job status"""
    job_id: str
    status: JobStatus
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class JobSubmitResponse(BaseModel):
    """Response schema for job submission"""
    job_id: str
    message: str = "Job submitted successfully"


class CachedResultResponse(BaseModel):
    """Response schema when returning cached result"""
    job_id: Optional[str] = None
    result: Dict[str, Any]
    cached: bool = True


class MetricsResponse(BaseModel):
    """Response schema for GET /metrics"""
    queue_depth: int
    active_workers: int
    total_jobs: int
    completed_jobs: int