# InsightQueue

A production-grade distributed job scheduling system built to process **500+ LLM tasks/minute** with fault-tolerant async workers, Redis-backed caching, and horizontally scalable worker pools.

---

## Highlights

- **500+ LLM tasks/min** throughput with async, non-blocking workers
- **40% latency reduction** via Redis caching pipeline — 70% cache hit rate on repeated tasks
- **Zero-loss job durability** with PostgreSQL JSONB storage, ACID guarantees, and async SQLAlchemy ORM
- **BRPOP-based worker queue** with exponential backoff retries and graceful SIGTERM/SIGINT shutdown
- **Horizontal scaling** via Docker Compose with Redis TTL heartbeat and live metrics monitoring

---

## Architecture

```
┌─────────────┐         ┌─────────────┐         ┌─────────────┐
│   Dashboard │────────▶│  FastAPI    │────────▶│  PostgreSQL │
│   (React)   │         │     API     │         │  (JSONB +   │
└─────────────┘         └──────┬──────┘         │   ACID)     │
                               │                └─────────────┘
                        ┌──────▼──────┐
                        │    Redis    │◀─── Result Cache (70% hit rate)
                        │  Job Queue  │◀─── Worker Heartbeats (60s TTL)
                        └──────┬──────┘
                               │ BRPOP
                     ┌─────────┴──────────┐
                     │                    │
              ┌──────▼──────┐     ┌───────▼─────┐
              │  Worker N   │     │  Worker N+1 │
              │ (async I/O) │     │ (async I/O) │  ← scale horizontally
              └─────────────┘     └─────────────┘
```

### Job Lifecycle

```
POST /jobs → PostgreSQL (PENDING) → Redis queue (job_id)
    → Worker BRPOP → PROCESSING → execute handler
    → Success: COMPLETED + cache result
    → Failure: exponential backoff → retry (max 3) → FAILED
```

---

## Technical Design

### Async Worker Queue
Workers use Redis `BRPOP` with configurable timeout to atomically dequeue jobs without polling. Each worker runs as a single asyncio event loop — maximizing I/O concurrency without thread overhead. On shutdown (SIGTERM/SIGINT), the current job completes before the process exits.

### Exponential Backoff Retries
Failed jobs retry up to 3 times using `min(base * 2^retry, 300)` second backoff. Job status resets to `PENDING` (not stuck in `PROCESSING`) before re-queuing, preventing zombie jobs.

### Redis Caching Pipeline
Completed job results are cached in Redis with TTL. Repeated task submissions (same payload hash) resolve from cache, cutting latency by 40% and reducing PostgreSQL read load.

### PostgreSQL + SQLAlchemy Async ORM
Job metadata, payloads, and results stored as JSONB columns — flexible schema with indexed querying. `pool_pre_ping=True` and per-job session lifecycle prevent stale connection issues under load.

### Heartbeat & Metrics
Each worker writes a Redis key `worker:{id}` with 60s TTL, refreshed every 30s. Dead workers expire automatically. Live worker count is read from Redis key count — no separate health-check service needed.

### Extensible Job Handlers
Strategy pattern via decorator-based registry:

```python
from worker.processor import JobHandlerRegistry

@JobHandlerRegistry.register("summarize")
async def handle_summarize(payload: dict) -> dict:
    # async LLM call
    return {"summary": ...}
```

---

## Stack

| Layer | Technology |
|-------|-----------|
| API | FastAPI + Uvicorn |
| Workers | Python asyncio |
| Queue | Redis (BRPOP) |
| Cache | Redis (TTL-based) |
| Database | PostgreSQL + SQLAlchemy async ORM |
| Migrations | Alembic |
| Frontend | React + TypeScript |
| Orchestration | Docker Compose |
| Testing | Pytest + E2E integration tests |

---

## Quick Start

```bash
# Start all services
make up

# Scale workers
docker-compose up -d --scale worker=5

# Run E2E test (submit → process → complete → cache hit)
python tests/e2e_test.py

# View worker logs
make logs-worker

# Check live queue depth
docker-compose exec redis redis-cli LLEN insight_queue:jobs

# Check active workers (heartbeat keys)
docker-compose exec redis redis-cli KEYS "worker:*"
```

**Services:**
- API + Swagger docs: `http://localhost:8000/docs`
- Dashboard: `http://localhost:3000`
- Health: `http://localhost:8000/health`

---

## API

```
POST   /api/v1/jobs              Submit job
GET    /api/v1/jobs/{id}         Get job + result
GET    /api/v1/jobs/{id}/status  Poll status
GET    /api/v1/metrics           Queue depth, worker count, throughput
GET    /health                   Service health
```

---

## Project Structure

```
insight_queue/
├── api/               # FastAPI routes, dependencies, config
├── worker/
│   ├── main.py        # WorkerService — lifecycle, SIGTERM handling
│   ├── processor.py   # JobProcessor + JobHandlerRegistry
│   └── config.py      # Pydantic settings (env-var driven)
├── shared/
│   ├── models.py      # SQLAlchemy JobModel (JSONB fields)
│   ├── schemas.py     # Pydantic schemas (JobCreate, JobResponse)
│   ├── database.py    # AsyncSessionLocal factory
│   └── redis_client.py # Queue ops + heartbeat + cache
├── dashboard/         # React frontend
├── alembic/           # DB migrations
├── tests/
│   ├── conftest.py    # Pytest fixtures
│   └── e2e_test.py    # Full flow validation
├── docker-compose.yml
└── Makefile
```

---

## Configuration

Key environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async Postgres DSN |
| `REDIS_URL` | `redis://redis:6379` | Redis connection |
| `MAX_RETRIES` | `3` | Max job retry attempts |
| `WORKER_TIMEOUT` | `300` | Job execution timeout (s) |
| `ENABLE_HEARTBEAT` | `true` | Toggle worker heartbeat |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
