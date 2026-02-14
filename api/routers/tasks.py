# Task management routes
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import hashlib
import json
import uuid
from datetime import datetime

from shared.database import get_db
from shared.redis_client import redis_client
from shared.models import JobModel
from shared.schemas import (
    JobCreate, JobResponse, JobSubmitResponse, 
    CachedResultResponse, JobStatus
)

router = APIRouter()


def compute_payload_hash(payload: dict) -> str:
    """Compute SHA256 hash of payload for caching"""
    payload_str = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(payload_str.encode()).hexdigest()


@router.post("/", response_model=JobSubmitResponse | CachedResultResponse, status_code=status.HTTP_201_CREATED)
async def submit_task(
    job_data: JobCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Submit a new task for processing.
    
    Logic:
    1. Compute payload hash
    2. Check Redis cache for existing result
    3. If cache hit: return cached result immediately
    4. If cache miss:
       a. Create job in database with PENDING status
       b. Push job ID to Redis queue
       c. Return job ID
    """
    # Compute payload hash for caching
    full_payload = {"type": job_data.type, "data": job_data.data}
    payload_hash = compute_payload_hash(full_payload)
    
    # Check cache for existing result
    cached_result = await redis_client.get_cached_result(payload_hash)
    if cached_result:
        # Cache hit - return cached result immediately
        try:
            result_data = json.loads(cached_result)
            return CachedResultResponse(
                job_id=None,
                result=result_data,
                cached=True
            )
        except json.JSONDecodeError:
            # If cached result is invalid JSON, continue to create new job
            pass
    
    # Cache miss - create new job
    job_id = str(uuid.uuid4())
    
    # Create job in database
    job = JobModel(
        id=job_id,
        payload_hash=payload_hash,
        job_type=job_data.type,
        payload_data=job_data.data,
        status=JobStatus.PENDING.value,
        retry_count=0,
    )
    
    db.add(job)
    await db.flush()  # Flush to get the job ID, but don't commit yet
    
    # Push job ID to Redis queue
    await redis_client.push_job(job_id)
    
    # Commit the transaction
    await db.commit()
    
    return JobSubmitResponse(
        job_id=job_id,
        message="Job submitted successfully"
    )


@router.get("/{job_id}", response_model=JobResponse)
async def get_task_status(
    job_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get status of a job by ID.
    
    Returns:
    - Job ID, status, result (if available), timestamps
    - 404 if job not found
    """
    # Query job from database
    result = await db.execute(
        select(JobModel).where(JobModel.id == job_id)
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found"
        )
    
    # Convert to response schema
    return JobResponse(
        job_id=job.id,
        status=JobStatus(job.status),
        result=job.result,
        created_at=job.created_at,
        completed_at=job.completed_at
    )