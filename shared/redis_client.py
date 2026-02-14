# Redis connection and queue management
import redis.asyncio as redis
import os
from typing import Optional

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_QUEUE_KEY = os.getenv("REDIS_QUEUE_KEY", "insight_queue:jobs")


class RedisClient:
    """Async Redis client wrapper with connection pooling"""
    
    def __init__(self):
        self.redis: Optional[redis.Redis] = None
        self.queue_key = REDIS_QUEUE_KEY
    
    async def connect(self):
        """Initialize Redis connection pool"""
        self.redis = await redis.from_url(
            REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=20,
        )
    
    async def disconnect(self):
        """Close Redis connection"""
        if self.redis:
            await self.redis.close()
            await self.redis.connection_pool.disconnect()
    
    async def push_job(self, job_id: str) -> None:
        """Push job ID to queue (LPUSH for FIFO)"""
        if not self.redis:
            raise RuntimeError("Redis client not connected")
        await self.redis.lpush(self.queue_key, job_id)
    
    async def pop_job(self, timeout: int = 5) -> Optional[str]:
        """Pop job ID from queue (BRPOP with timeout)"""
        if not self.redis:
            raise RuntimeError("Redis client not connected")
        result = await self.redis.brpop(self.queue_key, timeout=timeout)
        return result[1] if result else None
    
    async def get_queue_depth(self) -> int:
        """Get current queue depth"""
        if not self.redis:
            raise RuntimeError("Redis client not connected")
        return await self.redis.llen(self.queue_key)
    
    async def cache_result(self, payload_hash: str, result: str, ttl: int = 3600) -> None:
        """Cache job result with TTL"""
        if not self.redis:
            raise RuntimeError("Redis client not connected")
        cache_key = f"result:{payload_hash}"
        await self.redis.setex(cache_key, ttl, result)
    
    async def get_cached_result(self, payload_hash: str) -> Optional[str]:
        """Get cached result by payload hash"""
        if not self.redis:
            raise RuntimeError("Redis client not connected")
        cache_key = f"result:{payload_hash}"
        return await self.redis.get(cache_key)

    async def get_active_workers(self) -> int:
        """Get count of active workers based on heartbeat keys"""
        if not self.redis:
            raise RuntimeError("Redis client not connected")
        worker_keys = await self.redis.keys("worker:*")
        return len(worker_keys)

    async def get_worker_info(self) -> list:
        """Get detailed info about all active workers"""
        if not self.redis:
            raise RuntimeError("Redis client not connected")
        import json
        worker_keys = await self.redis.keys("worker:*")
        workers = []
        for key in worker_keys:
            data = await self.redis.get(key)
            if data:
                workers.append(json.loads(data))
        return workers


# Global Redis client instance
redis_client = RedisClient()