# Requirements Document

## Introduction

InsightQueue is a scalable, distributed Job Scheduling System designed to manage long-running AI tasks (like LLM summarization or RAG pipelines). The system decouples the user-facing API from the heavy-lifting worker nodes using a message queue architecture, ensuring high throughput and fault tolerance through a producer-consumer microservices pattern.

## Glossary

- **API_Gateway**: The producer service that accepts HTTP requests and manages job submission
- **Worker_Fleet**: The consumer services that execute jobs from the message queue
- **Message_Broker**: Redis-based queue system for job distribution
- **State_Store**: PostgreSQL database storing immutable job history
- **Dashboard**: React SPA for system visualization and monitoring
- **Job**: A unit of work representing an AI task with unique ID, status, and result
- **Cache_Layer**: Redis-based caching system for result storage and retrieval

## Requirements

### Requirement 1: Job Submission and Management

**User Story:** As a client application, I want to submit AI tasks for processing, so that I can offload compute-intensive work to the distributed system.

#### Acceptance Criteria

1. WHEN a client submits a task via POST /tasks with valid JSON payload, THE API_Gateway SHALL create a unique job ID and return it immediately
2. WHEN a task payload matches an existing cached result, THE API_Gateway SHALL return the cached result without creating a new job
3. WHEN a new job is created, THE API_Gateway SHALL persist the job with PENDING status to the State_Store
4. WHEN a job is persisted, THE API_Gateway SHALL push the job to the Message_Broker queue
5. WHEN invalid JSON payload is submitted, THE API_Gateway SHALL return appropriate error response with validation details

### Requirement 2: Job Status Tracking

**User Story:** As a client application, I want to check the status of submitted jobs, so that I can track progress and retrieve results when ready.

#### Acceptance Criteria

1. WHEN a client requests job status via GET /tasks/{id} with valid job ID, THE API_Gateway SHALL return current status and result if available
2. WHEN a client requests status for non-existent job ID, THE API_Gateway SHALL return appropriate not found error
3. WHEN a job is completed, THE API_Gateway SHALL return both status and result data
4. THE API_Gateway SHALL support status values: PENDING, PROCESSING, COMPLETED, FAILED

### Requirement 3: System Metrics and Monitoring

**User Story:** As a system administrator, I want to monitor queue depth and worker activity, so that I can ensure system health and performance.

#### Acceptance Criteria

1. WHEN metrics are requested via GET /metrics, THE API_Gateway SHALL return current queue depth
2. WHEN metrics are requested, THE API_Gateway SHALL return active worker count
3. THE API_Gateway SHALL provide metrics in JSON format suitable for monitoring tools

### Requirement 4: Distributed Job Processing

**User Story:** As the system, I want workers to process jobs reliably from the queue, so that submitted tasks are completed efficiently.

#### Acceptance Criteria

1. WHEN jobs are available in the Message_Broker, THE Worker_Fleet SHALL poll and retrieve jobs for processing
2. WHEN a worker picks up a job, THE Worker_Fleet SHALL update job status to PROCESSING in State_Store
3. WHEN a worker completes a job successfully, THE Worker_Fleet SHALL update status to COMPLETED with results
4. WHEN a worker encounters an error, THE Worker_Fleet SHALL implement retry logic up to 3 attempts
5. WHEN all retry attempts fail, THE Worker_Fleet SHALL mark job status as FAILED
6. THE Worker_Fleet SHALL simulate AI processing by sleeping 5-10 seconds with random jitter

### Requirement 5: Result Caching and Performance

**User Story:** As the system, I want to cache completed job results, so that identical requests can be served immediately without reprocessing.

#### Acceptance Criteria

1. WHEN a job completes successfully, THE Worker_Fleet SHALL store the result in Cache_Layer
2. WHEN checking for cached results, THE API_Gateway SHALL use payload hash as cache key
3. WHEN a cache hit occurs, THE API_Gateway SHALL return cached result without job creation
4. THE Cache_Layer SHALL persist results for efficient retrieval across system restarts

### Requirement 6: Data Persistence and State Management

**User Story:** As the system, I want to maintain immutable job history, so that all job states and results are permanently recorded.

#### Acceptance Criteria

1. WHEN a job is created, THE State_Store SHALL record job with unique ID, timestamp, and PENDING status
2. WHEN job status changes, THE State_Store SHALL update the record with new status and timestamp
3. WHEN a job completes, THE State_Store SHALL store the final result data
4. THE State_Store SHALL maintain complete audit trail of all job state transitions
5. THE State_Store SHALL ensure data consistency across concurrent worker operations

### Requirement 7: Real-time Dashboard and Visualization

**User Story:** As a system administrator, I want a visual dashboard showing system status, so that I can monitor operations and identify issues quickly.

#### Acceptance Criteria

1. WHEN the dashboard loads, THE Dashboard SHALL display auto-refreshing table of recent jobs
2. WHEN displaying job information, THE Dashboard SHALL show job ID, status, submission time, and completion time
3. THE Dashboard SHALL display real-time statistics including jobs in queue, jobs completed, and average latency
4. WHEN system metrics change, THE Dashboard SHALL update displays automatically without manual refresh
5. THE Dashboard SHALL provide clear visual indicators for different job statuses

### Requirement 8: System Architecture and Scalability

**User Story:** As a system architect, I want clear separation between API, workers, and data layers, so that the system is maintainable and horizontally scalable.

#### Acceptance Criteria

1. WHEN API_Gateway processes requests, THE Message_Broker and Worker_Fleet SHALL remain decoupled through queue interface
2. WHEN Worker_Fleet scales horizontally, THE Message_Broker SHALL distribute jobs across available workers
3. WHEN system components restart, THE State_Store SHALL maintain data consistency and job continuity
4. THE system SHALL support multiple worker instances processing jobs concurrently without conflicts

### Requirement 9: Infrastructure and Deployment

**User Story:** As a developer, I want containerized services with orchestration, so that the system can be deployed and managed consistently across environments.

#### Acceptance Criteria

1. WHEN the system is deployed, THE infrastructure SHALL provide Redis instance for Message_Broker and Cache_Layer
2. WHEN the system is deployed, THE infrastructure SHALL provide PostgreSQL instance for State_Store
3. WHEN services start, THE infrastructure SHALL ensure proper service dependencies and networking
4. THE infrastructure SHALL support local development through Docker Compose orchestration
5. THE infrastructure SHALL enable independent scaling of API_Gateway and Worker_Fleet components