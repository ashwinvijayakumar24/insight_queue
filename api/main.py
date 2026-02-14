# FastAPI application entry point
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from api.routers import tasks, metrics
from shared.redis_client import redis_client
from shared.database import engine
from shared.models import Base

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for startup/shutdown"""
    # Startup
    logger.info("Starting InsightQueue API...")
    await redis_client.connect()
    
    # Create database tables (for development)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    logger.info("API ready!")
    yield
    
    # Shutdown
    logger.info("Shutting down API...")
    await redis_client.disconnect()


app = FastAPI(
    title="InsightQueue API",
    description="Distributed Job Scheduling System",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
app.include_router(metrics.router, prefix="/metrics", tags=["metrics"])


@app.get("/")
async def root():
    return {"message": "InsightQueue API", "status": "running"}


@app.get("/health")
async def health():
    return {"status": "healthy"}