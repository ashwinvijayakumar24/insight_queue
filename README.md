# InsightQueue

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A small job queue in Python. A FastAPI service accepts jobs, stores them in
PostgreSQL and pushes their IDs onto a Redis list. Worker processes take jobs off
the list, run them, retry the ones that fail, and save the results.

It is a prototype of the scheduling side of an LLM task system. The two built-in
job handlers are mocks that sleep for a second or two, and no model is called.
There are no benchmarks.

## How it works

```
client ── POST /tasks/ ──> API ──> PostgreSQL   job row: payload, status, result
                            │
                            └────> Redis list   job ID
                                      │ BRPOP
                                      v
                                    worker ──> PostgreSQL   status and result
                                           └─> Redis        cached result, heartbeat
```

- **Status.** A job moves from `PENDING` to `PROCESSING` to `COMPLETED` or
  `FAILED`. PostgreSQL holds the record; Redis only carries job IDs.
- **Waiting for work.** Workers block on Redis `BRPOP`, which hands each ID to
  exactly one worker. A worker skips any job that is not `PENDING`.
- **Retries.** A job that raises or exceeds its timeout (300 s by default) goes
  back on the queue after 10, 20 and then 40 seconds. After three retries it is
  marked `FAILED` and the error is stored as its result.
- **Result cache.** The API hashes the job type and payload with SHA-256. If the
  same job finished in the last hour, it returns the cached result without
  creating a new job.
- **Heartbeats.** Each worker refreshes a Redis key every 30 seconds with a
  60-second expiry, so a dead worker drops out of the active count by itself.

## Run it

You need Docker with Compose.

```bash
make up                                        # Postgres, Redis, API, two workers
docker-compose up -d --scale worker=5          # more workers
make down
```

Submit a job, then look it up with the `job_id` that comes back:

```bash
curl -X POST localhost:8000/tasks/ -H 'Content-Type: application/json' \
  -d '{"type": "summarize", "data": {"text": "Some text"}}'
curl localhost:8000/tasks/<job_id>
```

With the services up, the end-to-end script submits a job, waits for it,
checks that a repeat is served from the cache, and reads the metrics:

```bash
make setup                                     # creates .env and venv/ (Python 3.11)
venv/bin/python tests/e2e_test.py
```

| Endpoint | Purpose |
|---|---|
| `POST /tasks/` | Submit a job, or get the cached result |
| `GET /tasks/{job_id}` | Status and result |
| `GET /metrics/` | Queue depth, active workers, total and completed jobs |
| `GET /health` | Confirms the API process is up |
| `GET /docs` | Generated API documentation |

Settings are environment variables. [.env.example](.env.example) lists the common
ones and [worker/config.py](worker/config.py) has the worker defaults.

## Add a job type

Register an async function in [worker/processor.py](worker/processor.py):

```python
@JobHandlerRegistry.register("word_count")
async def handle_word_count(payload_data):
    return {"words": len(payload_data["text"].split())}
```

A job type with no handler runs the `default` one, which echoes the payload.

## Layout

| Path | Contents |
|---|---|
| [api/](api) | FastAPI app and routes |
| [worker/](worker) | Worker loop, heartbeat, handlers, retry logic |
| [shared/](shared) | Database model, schemas, Redis client |
| [tests/](tests) | End-to-end script; there are no unit tests yet |
| [alembic/](alembic) | Migration scaffolding with no migrations; the API creates the table at startup |
| [dashboard/](dashboard) | Empty React placeholder, not built by default |

## Known limits

- **The Docker stack is untested since the latest fixes.** The end-to-end script
  passes against the real API and worker code with stand-ins for Redis and
  PostgreSQL. I have not rerun it on the full Compose setup.
- **A crash can lose a job.** `BRPOP` removes the ID before the work is done. If
  the worker dies mid-job, the row stays `PROCESSING` and nothing picks it up.
  The fix would be a processing list with a sweeper for stale jobs.
- **Submission has a race.** The API pushes the ID to Redis just before it commits
  the row. A fast worker can look for the row too early and drop the job.
- **One job at a time per worker.** `WORKER_CONCURRENCY` is defined but unused,
  and a worker also sleeps through the retry delay of a failed job. Adding
  workers is the only way to run more jobs at once.
- **Slow shutdown.** On SIGTERM a worker finishes its current job, but the
  heartbeat loop can take up to 30 seconds to notice. Docker's default is to kill
  the container after 10.
- **Local use only.** There is no authentication, and CORS allows every origin.
