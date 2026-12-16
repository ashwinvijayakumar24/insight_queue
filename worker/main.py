# Worker entry point
import asyncio
import signal
import logging
import json
import sys
from datetime import datetime
from typing import Optional

from sqlalchemy import text

from shared.database import AsyncSessionLocal, engine
from shared.redis_client import RedisClient
from worker.config import settings
from worker.processor import JobProcessor

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)


class WorkerService:
    """Worker service with lifecycle management"""

    def __init__(self):
        self.redis_client: Optional[RedisClient] = None
        self.shutdown_event = asyncio.Event()
        self.worker_key = f"worker:{settings.worker_id}"

    async def startup(self):
        """Initialize worker service"""
        logger.info(f"Starting InsightQueue Worker (ID: {settings.worker_id})")
        logger.info(f"Configuration: max_retries={settings.max_retries}, timeout={settings.worker_timeout}s")

        # Connect to Redis
        self.redis_client = RedisClient()
        await self.redis_client.connect()
        logger.info("Connected to Redis")

        # Verify PostgreSQL connectivity
        try:
            async with AsyncSessionLocal() as db:
                await db.execute(text("SELECT 1"))
            logger.info("Connected to PostgreSQL")
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise

        logger.info("Worker startup complete")

    async def shutdown(self):
        """Cleanup worker resources"""
        logger.info("Shutting down worker...")

        # Remove worker heartbeat key
        if self.redis_client and self.redis_client.redis:
            try:
                await self.redis_client.redis.delete(self.worker_key)
                logger.info("Removed worker heartbeat key")
            except Exception as e:
                logger.warning(f"Failed to remove worker heartbeat: {e}")

        # Close Redis connection
        if self.redis_client:
            await self.redis_client.disconnect()
            logger.info("Disconnected from Redis")

        # Dispose database engine
        await engine.dispose()
        logger.info("Disposed database engine")

        logger.info("Worker shutdown complete")

    async def process_queue_loop(self):
        """Main queue processing loop"""
        logger.info("Starting queue processing loop")

        while not self.shutdown_event.is_set():
            try:
                # Pop job from queue with timeout
                job_id = await self.redis_client.pop_job(timeout=settings.brpop_timeout)

                if job_id:
                    logger.info(f"Picked up job from queue: {job_id}")

                    # Create new database session for this job
                    async with AsyncSessionLocal() as db:
                        processor = JobProcessor(db, self.redis_client, settings)
                        success = await processor.process_job(job_id)

                        if success:
                            logger.info(f"Successfully processed job: {job_id}")
                        else:
                            logger.warning(f"Failed to process job: {job_id}")
                else:
                    # No job available, loop will continue
                    pass

            except asyncio.CancelledError:
                logger.info("Queue processing loop cancelled")
                break
            except Exception as e:
                logger.exception(f"Error in queue processing loop: {e}")
                # Don't exit worker on errors, continue processing
                await asyncio.sleep(1)

        logger.info("Queue processing loop stopped")

    async def heartbeat_loop(self):
        """Worker heartbeat loop for active worker tracking"""
        if not settings.enable_heartbeat:
            logger.info("Heartbeat disabled, skipping heartbeat loop")
            return

        logger.info(f"Starting heartbeat loop (interval: {settings.heartbeat_interval}s, ttl: {settings.heartbeat_ttl}s)")

        while not self.shutdown_event.is_set():
            try:
                # Update worker heartbeat in Redis
                heartbeat_data = {
                    "worker_id": settings.worker_id,
                    "last_heartbeat": datetime.utcnow().isoformat()
                }

                await self.redis_client.redis.setex(
                    self.worker_key,
                    settings.heartbeat_ttl,
                    json.dumps(heartbeat_data)
                )

                # Wait for next heartbeat interval
                await asyncio.sleep(settings.heartbeat_interval)

            except asyncio.CancelledError:
                logger.info("Heartbeat loop cancelled")
                break
            except Exception as e:
                logger.exception(f"Error in heartbeat loop: {e}")
                await asyncio.sleep(settings.heartbeat_interval)

        logger.info("Heartbeat loop stopped")

    async def run(self):
        """Run worker service"""
        try:
            # Startup
            await self.startup()

            # Setup signal handlers
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(
                    sig,
                    lambda s=sig: asyncio.create_task(self.handle_shutdown(s))
                )

            # Run event loops concurrently
            await asyncio.gather(
                self.process_queue_loop(),
                self.heartbeat_loop()
            )

        except Exception as e:
            logger.exception(f"Fatal error in worker: {e}")
            raise
        finally:
            await self.shutdown()

    async def handle_shutdown(self, sig):
        """Handle shutdown signals"""
        logger.info(f"Received signal {sig.name}, initiating graceful shutdown...")
        self.shutdown_event.set()


async def main():
    """Main entry point"""
    worker = WorkerService()
    await worker.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker interrupted by user")
    except Exception as e:
        logger.exception(f"Worker failed: {e}")
        sys.exit(1)
