# Worker configuration
from pydantic_settings import BaseSettings
from typing import Optional
import os
import uuid


class WorkerSettings(BaseSettings):
    """Worker configuration settings using Pydantic for validation"""

    # Database & Redis
    database_url: str
    redis_url: str
    redis_queue_key: str = "insight_queue:jobs"

    # Worker Identity
    worker_id: str = os.getenv("HOSTNAME", str(uuid.uuid4()))

    # Processing Configuration
    worker_concurrency: int = 5
    worker_timeout: int = 300  # Job timeout in seconds
    max_retries: int = 3
    retry_base_delay: int = 5  # Exponential backoff base
    brpop_timeout: int = 5  # Redis blocking timeout

    # Heartbeat (for active worker tracking)
    enable_heartbeat: bool = True
    heartbeat_interval: int = 30  # seconds
    heartbeat_ttl: int = 60  # seconds

    # Logging
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = False


# Singleton settings instance
settings = WorkerSettings()
