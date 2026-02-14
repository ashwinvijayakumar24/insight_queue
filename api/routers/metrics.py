# Metrics and monitoring routes
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from shared.database import get_db
from shared.redis_client import redis_client
from shared.models import JobModel
from shared.schemas import MetricsResponse, JobStatus

router = APIRouter()


@router.get("/", response_model=MetricsResponse)
async def get_metrics(
    db: AsyncSession = Depends(get_db)
):
    """
    Get system metrics including queue depth, active workers, and job statistics.
    
    Returns:
    - queue_depth: Number of jobs in Redis queue
    - active_workers: Number of active workers (placeholder - to be implemented)
    - total_jobs: Total number of jobs in database
    - completed_jobs: Number of completed jobs
    """
    # Get queue depth from Redis
    queue_depth = await redis_client.get_queue_depth()
    
    # Get total jobs count
    total_result = await db.execute(
        select(func.count(JobModel.id))
    )
    total_jobs = total_result.scalar() or 0
    
    # Get completed jobs count
    completed_result = await db.execute(
        select(func.count(JobModel.id)).where(
            JobModel.status == JobStatus.COMPLETED.value
        )
    )
    completed_jobs = completed_result.scalar() or 0
    
    # Get active workers from Redis heartbeat keys
    active_workers = await redis_client.get_active_workers()
    
    return MetricsResponse(
        queue_depth=queue_depth,
        active_workers=active_workers,
        total_jobs=total_jobs,
        completed_jobs=completed_jobs
    )