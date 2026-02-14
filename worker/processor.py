# Job processing logic
import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, Callable, Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from shared.models import JobModel
from shared.schemas import JobStatus
from shared.redis_client import RedisClient
from worker.config import WorkerSettings

logger = logging.getLogger(__name__)


class JobHandlerRegistry:
    """Registry for job type handlers using Strategy Pattern"""

    _handlers: Dict[str, Callable] = {}

    @classmethod
    def register(cls, job_type: str):
        """Decorator for registering job handlers"""
        def decorator(func: Callable):
            cls._handlers[job_type] = func
            logger.info(f"Registered handler for job type: {job_type}")
            return func
        return decorator

    @classmethod
    def get_handler(cls, job_type: str) -> Callable:
        """Get handler for job type, returns default handler if not found"""
        return cls._handlers.get(job_type, cls._handlers.get("default"))


# MVP Job Handlers
@JobHandlerRegistry.register("summarize")
async def handle_summarize(payload_data: Dict[str, Any]) -> Dict[str, Any]:
    """Mock text summarization handler"""
    text = payload_data.get("text", "")
    logger.info(f"Processing summarize job with text length: {len(text)}")

    # Simulate processing time
    await asyncio.sleep(2)

    # Mock result
    summary = f"Summary of text (length: {len(text)}): {text[:50]}..."
    return {
        "summary": summary,
        "original_length": len(text),
        "summary_length": len(summary),
        "processed_at": datetime.utcnow().isoformat()
    }


@JobHandlerRegistry.register("default")
async def handle_default(payload_data: Dict[str, Any]) -> Dict[str, Any]:
    """Default handler for unknown job types"""
    logger.info(f"Processing default job with payload: {payload_data}")

    # Simulate processing time
    await asyncio.sleep(1)

    return {
        "status": "processed",
        "payload": payload_data,
        "processed_at": datetime.utcnow().isoformat()
    }


class JobProcessor:
    """Core job processing logic with retry mechanism"""

    def __init__(self, db: AsyncSession, redis_client: RedisClient, config: WorkerSettings):
        self.db = db
        self.redis = redis_client
        self.config = config

    async def process_job(self, job_id: str) -> bool:
        """
        Process a job by ID.
        Returns True if job was successfully processed, False otherwise.
        """
        try:
            logger.info(f"Processing job: {job_id}")

            # Fetch job from database
            result = await self.db.execute(
                select(JobModel).where(JobModel.id == job_id)
            )
            job = result.scalar_one_or_none()

            if not job:
                logger.error(f"Job not found: {job_id}")
                return False

            # Verify job status is PENDING (prevent duplicate processing)
            if job.status != JobStatus.PENDING.value:
                logger.warning(f"Job {job_id} is not PENDING (status: {job.status}), skipping")
                return False

            # Update status to PROCESSING
            job.status = JobStatus.PROCESSING.value
            job.updated_at = datetime.utcnow()
            await self.db.commit()
            logger.info(f"Job {job_id} status updated to PROCESSING")

            # Execute job with timeout
            try:
                result = await asyncio.wait_for(
                    self.execute_job(job),
                    timeout=self.config.worker_timeout
                )
                await self.handle_success(job, result)
                return True

            except asyncio.TimeoutError:
                logger.error(f"Job {job_id} timed out after {self.config.worker_timeout}s")
                await self.handle_failure(job, TimeoutError(f"Job exceeded timeout of {self.config.worker_timeout}s"))
                return False

            except Exception as e:
                logger.exception(f"Error executing job {job_id}: {e}")
                await self.handle_failure(job, e)
                return False

        except Exception as e:
            logger.exception(f"Critical error processing job {job_id}: {e}")
            return False

    async def execute_job(self, job: JobModel) -> Dict[str, Any]:
        """Execute job handler based on job_type"""
        handler = JobHandlerRegistry.get_handler(job.job_type)

        if not handler:
            raise ValueError(f"No handler found for job type: {job.job_type}")

        logger.info(f"Executing handler for job {job.id} (type: {job.job_type})")
        result = await handler(job.payload_data)
        return result

    async def handle_success(self, job: JobModel, result: Dict[str, Any]) -> None:
        """Handle successful job completion"""
        logger.info(f"Job {job.id} completed successfully")

        # Update job in database
        job.status = JobStatus.COMPLETED.value
        job.result = result
        job.completed_at = datetime.utcnow()
        job.updated_at = datetime.utcnow()
        await self.db.commit()

        # Cache result in Redis
        try:
            result_json = json.dumps(result)
            await self.redis.cache_result(job.payload_hash, result_json, ttl=3600)
            logger.info(f"Cached result for job {job.id} (hash: {job.payload_hash})")
        except Exception as e:
            logger.warning(f"Failed to cache result for job {job.id}: {e}")

    async def handle_failure(self, job: JobModel, error: Exception) -> None:
        """Handle job failure with retry logic"""
        logger.error(f"Job {job.id} failed: {error}")

        # Check if we should retry
        if await self.should_retry(job):
            # Increment retry count
            job.retry_count += 1

            # Calculate exponential backoff delay
            delay = min(self.config.retry_base_delay * (2 ** job.retry_count), 300)
            logger.info(f"Retrying job {job.id} (attempt {job.retry_count}/{self.config.max_retries}) after {delay}s")

            # Sleep for backoff delay
            await asyncio.sleep(delay)

            # Reset status to PENDING
            job.status = JobStatus.PENDING.value
            job.updated_at = datetime.utcnow()
            await self.db.commit()

            # Re-push to queue
            try:
                await self.redis.push_job(job.id)
                logger.info(f"Re-queued job {job.id} for retry")
            except Exception as e:
                logger.error(f"Failed to re-queue job {job.id}: {e}")
        else:
            # Mark as permanently failed
            job.status = JobStatus.FAILED.value
            job.result = {
                "error": str(error),
                "error_type": type(error).__name__,
                "retry_count": job.retry_count,
                "failed_at": datetime.utcnow().isoformat()
            }
            job.completed_at = datetime.utcnow()
            job.updated_at = datetime.utcnow()
            await self.db.commit()
            logger.error(f"Job {job.id} permanently failed after {job.retry_count} retries")

    async def should_retry(self, job: JobModel) -> bool:
        """Determine if job should be retried"""
        return job.retry_count < self.config.max_retries
