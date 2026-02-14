# InsightQueue

A distributed job scheduling and processing system built with FastAPI, PostgreSQL, Redis, and React.

## Architecture Overview

```
┌─────────────┐         ┌─────────────┐         ┌─────────────┐
│   Dashboard │────────▶│  FastAPI    │────────▶│  PostgreSQL │
│   (React)   │         │     API     │         │  Database   │
└─────────────┘         └──────┬──────┘         └─────────────┘
                               │
                               │
                        ┌──────▼──────┐
                        │    Redis    │
                        │    Queue    │
                        └──────┬──────┘
                               │
                     ┌─────────┴─────────┐
                     │                   │
              ┌──────▼──────┐     ┌─────▼───────┐
              │   Worker 1  │     │  Worker 2   │
              │  (Scalable) │     │ (Scalable)  │
              └─────────────┘     └─────────────┘
```

## Components

### API Service
- **Technology**: FastAPI + Uvicorn
- **Port**: 8000
- **Responsibilities**:
  - RESTful API endpoints for job management
  - Job submission and status querying
  - Metrics and monitoring endpoints
  - WebSocket support for real-time updates

### Worker Service
- **Technology**: Python async workers
- **Scalability**: Horizontal scaling via Docker Compose
- **Responsibilities**:
  - Poll Redis queue for pending jobs
  - Execute jobs asynchronously
  - Update job status in PostgreSQL
  - Handle retries and error handling

### Dashboard
- **Technology**: React + TypeScript
- **Port**: 3000
- **Responsibilities**:
  - Visual job monitoring
  - Job submission interface
  - Real-time status updates
  - System metrics visualization

### Data Stores
- **PostgreSQL**: Persistent storage for job metadata, results, and history
- **Redis**: High-performance queue for job distribution and caching

## Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- Make (optional, for convenience commands)

For local development:
- Python 3.11+
- Node.js 18+

## Quick Start

### 1. Clone and Setup

```bash
# Clone the repository
git clone <repository-url>
cd insight_queue

# Copy environment file
cp .env.example .env

# (Optional) Modify .env with your settings
```

### 2. Start All Services

```bash
# Using Make
make up

# Or using Docker Compose directly
docker-compose up -d
```

### 3. Verify Services

```bash
# Check service status
docker-compose ps

# View logs
make logs

# Or
docker-compose logs -f
```

### 4. Access Services

- **API Documentation**: http://localhost:8000/docs
- **Dashboard**: http://localhost:3000
- **API Health**: http://localhost:8000/health

## API Endpoints

### Job Management

```
POST   /api/v1/jobs          - Submit a new job
GET    /api/v1/jobs          - List all jobs
GET    /api/v1/jobs/{id}     - Get job details
DELETE /api/v1/jobs/{id}     - Cancel a job
GET    /api/v1/jobs/{id}/status - Get job status
```

### Metrics

```
GET    /api/v1/metrics       - System metrics
GET    /api/v1/metrics/queue - Queue statistics
```

### Health

```
GET    /health               - Health check endpoint
```

## Development Workflow

### Local Development Setup

```bash
# Setup virtual environment and install dependencies
make setup

# Activate virtual environment
source venv/bin/activate

# Start services
make up
```

### Running Tests

```bash
# Run all tests with coverage
make test

# Or directly with pytest
pytest tests/ -v --cov
```

### Database Migrations

```bash
# Apply migrations
make migrate

# Create a new migration
make migration

# Access database shell
make shell-db
```

### Scaling Workers

```bash
# Scale to 5 workers
docker-compose up -d --scale worker=5

# Or use Make target
make scale-workers
# (You'll be prompted for the number)
```

### Accessing Container Shells

```bash
# API container
make shell-api

# Worker container
make shell-worker

# PostgreSQL
make shell-db

# Redis
make shell-redis
```

## Configuration

### Environment Variables

Key configuration options in `.env`:

- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_URL`: Redis connection string
- `REDIS_QUEUE_KEY`: Redis queue key prefix
- `LOG_LEVEL`: Logging level (DEBUG, INFO, WARNING, ERROR)
- `POOL_SIZE`: Database connection pool size
- `MAX_OVERFLOW`: Max additional connections beyond pool size

### Docker Compose Profiles

Modify `docker-compose.yml` to:
- Adjust resource limits
- Change port mappings
- Configure volume mounts
- Set replica counts

## Monitoring

### Health Checks

All services include health checks:

```bash
# Check overall health
make health

# Individual service health
curl http://localhost:8000/health
```

### Logs

```bash
# All services
make logs

# Specific service
make logs-api
make logs-worker

# Docker Compose
docker-compose logs -f <service-name>
```

## Troubleshooting

### Services Won't Start

```bash
# Check service status
docker-compose ps

# View detailed logs
docker-compose logs

# Restart services
make down && make up
```

### Database Connection Issues

```bash
# Verify PostgreSQL is running
docker-compose exec postgres pg_isready

# Check database exists
make shell-db
\l  # List databases
```

### Redis Connection Issues

```bash
# Test Redis connectivity
docker-compose exec redis redis-cli ping
# Should return PONG
```

### Port Conflicts

If ports 3000, 5432, 6379, or 8000 are in use:
1. Stop conflicting services
2. Or modify port mappings in `docker-compose.yml`

## Cleanup

```bash
# Stop services (keep volumes)
make down

# Stop services and remove volumes
docker-compose down -v

# Full cleanup (containers, volumes, cache)
make clean
```

## Project Structure

```
insight_queue/
├── api/                    # FastAPI application
│   ├── routers/           # API route handlers
│   ├── main.py            # Application entry point
│   ├── config.py          # Configuration management
│   └── dependencies.py    # Dependency injection
├── worker/                # Worker service
│   ├── main.py            # Worker entry point
│   ├── processor.py       # Job processing logic
│   └── config.py          # Worker configuration
├── shared/                # Shared code
│   ├── models.py          # SQLAlchemy models
│   ├── schemas.py         # Pydantic schemas
│   ├── database.py        # Database utilities
│   └── redis_client.py    # Redis utilities
├── dashboard/             # React frontend
│   ├── src/               # Source code
│   └── public/            # Static assets
├── alembic/               # Database migrations
│   └── versions/          # Migration scripts
├── tests/                 # Test suite
├── docker-compose.yml     # Service orchestration
├── Dockerfile.*           # Container definitions
├── requirements.txt       # Python dependencies
└── Makefile              # Development commands
```

## Contributing

1. Create a feature branch
2. Make your changes
3. Run tests: `make test`
4. Submit a pull request

## License

[Your License Here]

## Support

For issues and questions:
- GitHub Issues: [Repository Issues URL]
- Documentation: [Documentation URL]
