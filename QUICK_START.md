# InsightQueue Quick Start Guide

## 🚀 Getting Started in 5 Minutes

### 1. Start Services

```bash
# Start all services (API, Worker, PostgreSQL, Redis)
make up

# Wait ~10 seconds for services to initialize
```

### 2. Verify Services

```bash
# Check all services are healthy
docker-compose ps

# Expected output:
# insightqueue-api       running (healthy)
# insightqueue-worker    running
# insightqueue-postgres  running (healthy)
# insightqueue-redis     running (healthy)
```

### 3. Run End-to-End Test

```bash
# Automated test that validates the entire workflow
python tests/e2e_test.py
```

### 4. Submit a Test Job

```bash
# Submit a summarization job
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "type": "summarize",
    "data": {
      "text": "This is a test document for the InsightQueue system. The worker will process this and return a summary."
    }
  }'

# Response:
# {
#   "job_id": "550e8400-e29b-41d4-a716-446655440000",
#   "message": "Job submitted successfully"
# }
```

### 5. Check Job Status

```bash
# Replace JOB_ID with the ID from step 4
curl http://localhost:8000/tasks/JOB_ID

# Response (when complete):
# {
#   "job_id": "550e8400-e29b-41d4-a716-446655440000",
#   "status": "COMPLETED",
#   "result": {
#     "summary": "Summary of text (length: 124): This is a test document...",
#     "original_length": 124,
#     "summary_length": 72,
#     "processed_at": "2025-02-07T12:34:56.789Z"
#   },
#   "created_at": "2025-02-07T12:34:54.123Z",
#   "completed_at": "2025-02-07T12:34:56.789Z"
# }
```

### 6. View System Metrics

```bash
curl http://localhost:8000/metrics | jq

# Response:
# {
#   "queue_depth": 0,
#   "active_workers": 2,
#   "total_jobs": 1,
#   "completed_jobs": 1
# }
```

## 📊 Monitoring Commands

### View Worker Logs
```bash
make logs-worker
```

### View API Logs
```bash
make logs-api
```

### Check Queue Depth
```bash
docker-compose exec redis redis-cli LLEN insight_queue:jobs
```

### Check Active Workers
```bash
docker-compose exec redis redis-cli KEYS "worker:*"
```

### Query Database
```bash
make shell-db

# Then run:
SELECT id, job_type, status, retry_count FROM jobs;
```

## 🔄 Scaling Workers

```bash
# Scale to 5 workers
docker-compose up -d --scale worker=5

# Verify
curl http://localhost:8000/metrics | jq '.active_workers'
```

## 🛑 Stop Services

```bash
# Stop all services (keeps data)
make down

# Clean everything (removes volumes and data)
make clean
```

## 🔍 Common Operations

### Test Cache Hit
```bash
# Submit the same job twice
JOB_DATA='{"type":"summarize","data":{"text":"Test document"}}'

# First submission - creates job
curl -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d "$JOB_DATA"

# Wait 3 seconds for processing

# Second submission - returns cached result
curl -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d "$JOB_DATA"
# Response includes: "cached": true
```

### Force Rebuild
```bash
make rebuild
```

### Check Service Health
```bash
make health
```

## 📝 Available Job Types

### Summarize (MVP Handler)
```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "type": "summarize",
    "data": {"text": "Your text here"}
  }'
```

### Default (Catch-all Handler)
```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "type": "unknown_type",
    "data": {"any": "data"}
  }'
```

## 🐛 Troubleshooting

### Worker Not Processing Jobs

1. Check worker logs:
```bash
make logs-worker
```

2. Verify worker is running:
```bash
docker-compose ps worker
```

3. Check queue has jobs:
```bash
docker-compose exec redis redis-cli LLEN insight_queue:jobs
```

### No Active Workers in Metrics

1. Check heartbeat keys:
```bash
docker-compose exec redis redis-cli KEYS "worker:*"
```

2. If empty, restart workers:
```bash
docker-compose restart worker
```

### Job Stuck in PENDING

1. Check worker logs for errors
2. Verify database connection:
```bash
make shell-db
SELECT * FROM jobs WHERE status = 'PENDING';
```

### Port Already in Use

```bash
# Check what's using port 8000
lsof -i :8000

# Or change the port in docker-compose.yml:
# ports:
#   - "8080:8000"  # Use 8080 instead
```

## 🎯 What's Working

✅ API receives job submissions
✅ Jobs stored in PostgreSQL
✅ Jobs queued in Redis
✅ Workers poll and process jobs
✅ Job status updates correctly
✅ Results cached in Redis
✅ Duplicate submissions return cached results
✅ Retry logic on failures
✅ Active worker tracking
✅ Graceful shutdown
✅ Horizontal scaling (multiple workers)

## 📚 Additional Resources

- Full implementation details: `IMPLEMENTATION_SUMMARY.md`
- Original plan: See plan mode transcript
- API documentation: http://localhost:8000/docs (when running)
- Worker configuration: `worker/config.py`
- Job handlers: `worker/processor.py`

## 💡 Tips

- Workers log extensively - use `make logs-worker` to debug
- Jobs take ~2 seconds to process (simulated delay)
- Results are cached for 1 hour
- Workers auto-retry failed jobs up to 3 times
- Use `jq` for pretty-printing JSON responses
- Scale workers based on queue depth and throughput needs
