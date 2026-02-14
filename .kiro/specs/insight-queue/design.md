# Design Document: InsightQueue

## Overview

InsightQueue implements a distributed job scheduling system using a producer-consumer architecture pattern. The system decouples job submission from execution through a Redis-based message queue, enabling horizontal scaling and fault tolerance. The architecture consists of five main components: API Gateway (producer), Message Broker (Redis), Worker Fleet (consumers), State Store (PostgreSQL), and Dashboard (React SPA).

The system is designed to handle long-running AI tasks with high throughput while maintaining data consistency and providing real-time monitoring capabilities. Key design principles include stateless workers, immutable job history, result caching for performance, and comprehensive retry mechanisms for reliability.

## Architecture

### System Architecture Diagram

```mermaid
graph TB
    Client[Client Applications] --> API[API Gateway<br/>FastAPI]
    API --> Cache[Redis Cache<br/>Result Storage]
    API --> DB[(PostgreSQL<br/>State Store)]
    API --> Queue[Redis Queue<br/>Message Broker]
    
    Queue --> W1[Worker 1<br/>Python Process]
    Queue --> W2[Worker 2<br/>Python Process]
    Queue --> W3[Worker N<br/>Python Process]
    
    W1 --> DB
    W2 --> DB
    W3 --> DB
    
    W1 --> Cache
    W2 --> Cache
    W3 --> Cache
    
    Dashboard[React Dashboard] --> API
    
    subgraph "Docker Compose Environment"
        API
        Cache
        DB
        Queue
        W1
        W2
        W3
        Dashboard
    end
```

### Component Interaction Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API Gateway
    participant R as Redis Cache
    participant Q as Redis Queue
    participant W as Worker
    participant D as PostgreSQL
    
    C->>A: POST /tasks {payload}
    A->>R: Check cache (hash(payload))
    alt Cache Hit
        R-->>A: Return cached result
        A-->>C: Return result immediately
    else Cache Miss
        A->>D: Insert job (PENDING)
        A->>Q: Push job to queue
        A-->>C: Return job_id
        
        Q->>W: Poll and retrieve job
        W->>D: Update status (PROCESSING)
        W->>W: Execute AI task (sleep 5-10s)
        W->>D: Update status (COMPLETED)
        W->>R: Cache result
    end
    
    C->>A: GET /tasks/{id}
    A->>D: Query job status
    A-->>C: Return status + result
```

## Components and Interfaces

### API Gateway (FastAPI)

**Responsibilities:**
- HTTP request handling and validation
- Payload hashing for cache key generation
- Job creation and status retrieval
- System metrics aggregation
- Result caching coordination

**Key Interfaces:**
```python
# Job submission endpoint
POST /tasks
Request: {"type": "summarize", "data": "..."}
Response: {"job_id": "uuid-string"} | {"result": "cached-data"}

# Status checking endpoint  
GET /tasks/{job_id}
Response: {
    "job_id": "uuid",
    "status": "PENDING|PROCESSING|COMPLETED|FAILED",
    "result": "data" | null,
    "created_at": "timestamp",
    "completed_at": "timestamp" | null
}

# Metrics endpoint
GET /metrics
Response: {
    "queue_depth": 42,
    "active_workers": 3,
    "total_jobs": 1000,
    "completed_jobs": 950
}
```

**Technical Implementation:**
- Async FastAPI with Pydantic validation
- SQLAlchemy async sessions with connection pooling
- Redis async client for cache and queue operations
- Structured logging for observability

### Message Broker (Redis)

**Queue Strategy Decision:**
Based on research, Redis Lists provide the optimal balance for this use case:
- **Redis Lists**: Simple FIFO semantics, durable across restarts, atomic operations
- **Redis Streams**: More complex, better for fan-out scenarios we don't need

**Implementation Details:**
- Use `LPUSH` for job enqueueing (producer side)
- Use `BRPOP` for job dequeuing with blocking (consumer side)
- Queue key: `insight_queue:jobs`
- Timeout configuration for graceful shutdown

### Worker Fleet (Python Processes)

**Worker Architecture:**
- Stateless Python processes for horizontal scaling
- Polling-based job consumption with graceful shutdown
- Retry mechanism with exponential backoff
- Comprehensive error handling and logging

**Job Processing Flow:**
1. Poll Redis queue with `BRPOP` (blocking pop with timeout)
2. Update job status to PROCESSING in PostgreSQL
3. Execute simulated AI task (sleep 5-10s with jitter)
4. Handle success: Update to COMPLETED, cache result
5. Handle failure: Implement retry logic, eventual FAILED status

**Retry Strategy:**
- Maximum 3 retry attempts per job
- Exponential backoff: 2^attempt seconds (2s, 4s, 8s)
- Jitter addition to prevent thundering herd: ±25% random variance
- Dead letter handling: Jobs exceeding retries marked as FAILED

### State Store (PostgreSQL)

**Database Schema:**
```sql
CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payload_hash VARCHAR(64) NOT NULL,
    job_type VARCHAR(50) NOT NULL,
    payload_data JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    result JSONB NULL,
    retry_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE NULL
);

CREATE INDEX idx_jobs_status ON jobs(status);
CREATE INDEX idx_jobs_created_at ON jobs(created_at);
CREATE INDEX idx_jobs_payload_hash ON jobs(payload_hash);
```

**Connection Management:**
- SQLAlchemy async engine with connection pooling
- Pool size: 10 connections, max overflow: 20
- Connection health checks with `pool_pre_ping=True`
- Proper session lifecycle management per request

### Dashboard (React SPA)

**Real-time Features:**
- Auto-refreshing job table (5-second intervals)
- Live metrics cards with WebSocket or polling
- Job status filtering and search capabilities
- Responsive design for mobile monitoring

**Key Components:**
- JobTable: Paginated list with status indicators
- MetricsCards: Queue depth, completion rate, average latency
- StatusFilter: Filter jobs by PENDING/PROCESSING/COMPLETED/FAILED
- RefreshControls: Manual refresh and auto-refresh toggle

## Data Models

### Core Data Structures

**Job Model (Pydantic/SQLAlchemy):**
```python
from enum import Enum
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel
from sqlalchemy import Column, String, DateTime, Integer, JSON

class JobStatus(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING" 
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class JobCreate(BaseModel):
    type: str
    data: Dict[str, Any]

class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

class JobModel(Base):
    __tablename__ = "jobs"
    
    id = Column(String, primary_key=True)
    payload_hash = Column(String(64), nullable=False)
    job_type = Column(String(50), nullable=False)
    payload_data = Column(JSON, nullable=False)
    status = Column(String(20), default="PENDING")
    result = Column(JSON, nullable=True)
    retry_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
```

**Cache Key Strategy:**
- Result cache: `result:{sha256(payload)}`
- Metrics cache: `metrics:current` (TTL: 30 seconds)
- Job status cache: `job:{job_id}` (TTL: 60 seconds)

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Based on the prework analysis, the following properties capture the essential correctness requirements:

### Property 1: Job Creation Consistency
*For any* valid task payload submitted to the API Gateway, the system should create a unique job ID, persist the job with PENDING status in the State Store, and push the job to the Message Broker queue.
**Validates: Requirements 1.1, 1.3, 1.4, 6.1**

### Property 2: Cache Hit Behavior  
*For any* task payload that has been previously processed, submitting the same payload should return the cached result immediately without creating a new job.
**Validates: Requirements 1.2, 5.3**

### Property 3: Input Validation
*For any* invalid JSON payload submitted to the API Gateway, the system should return an appropriate error response with validation details.
**Validates: Requirements 1.5**

### Property 4: Status Retrieval Consistency
*For any* valid job ID, requesting job status should return the current status and result data if available, while non-existent job IDs should return appropriate not found errors.
**Validates: Requirements 2.1, 2.2, 2.3**

### Property 5: Status Value Constraints
*For any* job in the system, the status should only be one of the four valid values: PENDING, PROCESSING, COMPLETED, or FAILED.
**Validates: Requirements 2.4**

### Property 6: Metrics Completeness
*For any* metrics request, the API Gateway should return a valid JSON response containing queue depth and active worker count.
**Validates: Requirements 3.1, 3.2, 3.3**

### Property 7: Worker Job Processing
*For any* job available in the Message Broker, workers should poll and retrieve jobs, update status to PROCESSING, and upon completion update to COMPLETED with results.
**Validates: Requirements 4.1, 4.2, 4.3**

### Property 8: Retry Logic Consistency
*For any* job that encounters processing errors, the worker should implement retry logic up to 3 attempts before marking the job as FAILED.
**Validates: Requirements 4.4, 4.5**

### Property 9: Processing Time Bounds
*For any* job processed by workers, the simulated AI processing time should fall within the 5-10 second range with jitter.
**Validates: Requirements 4.6**

### Property 10: Result Caching Round-trip
*For any* successfully completed job, the result should be stored in the Cache Layer and retrievable using the payload hash as the cache key.
**Validates: Requirements 5.1, 5.2**

### Property 11: Cache Persistence
*For any* cached result, the data should persist across system restarts and remain retrievable.
**Validates: Requirements 5.4**

### Property 12: State Store Audit Trail
*For any* job state transition, the State Store should update the record with the new status and timestamp, maintaining a complete audit trail.
**Validates: Requirements 6.2, 6.3, 6.4**

### Property 13: Concurrent Operation Safety
*For any* set of concurrent worker operations, the State Store should ensure data consistency without conflicts.
**Validates: Requirements 6.5**

### Property 14: Dashboard Display Format
*For any* job displayed in the dashboard, the information should include job ID, status, submission time, and completion time with appropriate visual indicators.
**Validates: Requirements 7.2, 7.5**

### Property 15: Dashboard Metrics Display
*For any* dashboard load or refresh, the system should display real-time statistics including jobs in queue, jobs completed, and average latency.
**Validates: Requirements 7.3**

### Property 16: Auto-refresh Behavior
*For any* system metric changes, the dashboard should update displays automatically without manual refresh.
**Validates: Requirements 7.4**

### Property 17: Horizontal Scaling Distribution
*For any* multiple worker instances, the Message Broker should distribute jobs across available workers without conflicts.
**Validates: Requirements 8.2, 8.4**

### Property 18: System Restart Consistency
*For any* system component restart, the State Store should maintain data consistency and job continuity.
**Validates: Requirements 8.3**

<function_calls>
<invoke name="prework">
<parameter name="featureName">insight-queue

## Error Handling

### API Gateway Error Handling
- **Validation Errors**: Return 422 with detailed field-level validation messages
- **Not Found Errors**: Return 404 for non-existent job IDs with clear error messages
- **Internal Errors**: Return 500 with correlation IDs for debugging, log full stack traces
- **Rate Limiting**: Implement request rate limiting to prevent abuse
- **Timeout Handling**: Set appropriate timeouts for database and Redis operations

### Worker Error Handling
- **Job Processing Failures**: Implement exponential backoff retry (2s, 4s, 8s) with jitter
- **Database Connection Failures**: Retry database operations with circuit breaker pattern
- **Redis Connection Failures**: Graceful degradation with connection retry logic
- **Poison Message Handling**: Move jobs to dead letter queue after max retries
- **Graceful Shutdown**: Handle SIGTERM signals to complete current jobs before shutdown

### System-Level Error Handling
- **Service Discovery**: Health checks for all components with automatic failover
- **Data Consistency**: Transaction rollback on partial failures
- **Monitoring Integration**: Structured logging with correlation IDs across services
- **Alert Thresholds**: Configure alerts for high error rates, queue depth, and processing delays

## Testing Strategy

### Dual Testing Approach
The system will employ both unit testing and property-based testing for comprehensive coverage:

- **Unit Tests**: Verify specific examples, edge cases, and error conditions
- **Property Tests**: Verify universal properties across all inputs using generated test data
- Both approaches are complementary and necessary for ensuring system correctness

### Property-Based Testing Configuration
- **Testing Framework**: Hypothesis (Python) for property-based testing
- **Test Iterations**: Minimum 100 iterations per property test for thorough coverage
- **Test Tagging**: Each property test tagged with format: **Feature: insight-queue, Property {number}: {property_text}**
- **Requirements Traceability**: Each test references the design document property it validates

### Unit Testing Focus Areas
- **API Endpoint Testing**: Request/response validation, error handling, edge cases
- **Database Operations**: CRUD operations, transaction handling, connection pooling
- **Redis Operations**: Queue operations, caching behavior, connection management
- **Worker Logic**: Job processing, retry mechanisms, status updates
- **Integration Testing**: End-to-end workflows, service interactions

### Testing Infrastructure
- **Test Databases**: Isolated PostgreSQL and Redis instances for testing
- **Test Data Generation**: Factory patterns for creating test jobs and payloads
- **Mocking Strategy**: Mock external dependencies while testing real business logic
- **Performance Testing**: Load testing with k6 for throughput and latency validation
- **Contract Testing**: API contract validation between services

### Continuous Integration
- **Automated Testing**: All tests run on every commit and pull request
- **Test Coverage**: Maintain >90% code coverage with quality metrics
- **Property Test Reporting**: Detailed reporting of property test failures with counterexamples
- **Performance Benchmarks**: Automated performance regression detection