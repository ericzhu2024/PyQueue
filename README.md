# PyQueue

A distributed task queue system built in Python, inspired by Celery. Supports priority-based scheduling, automatic retries, and real-time monitoring — designed to handle async workloads across multiple independent worker processes.

## Motivation

Most backend systems need async processing. When a user submits a task that takes 30 seconds to complete, blocking the main thread is not an option. PyQueue decouples task submission from execution, allowing the API to return immediately while workers process jobs in the background.

## Architecture

```
Client
  │
  ▼
FastAPI (task submission + status API)
  │
  ▼
Redis (priority queue + task state)
  │
  ▼
Worker processes (concurrent, independently scalable)
  │
  ▼
Prometheus /metrics (observability)
```

- **Producer**: FastAPI receives task submissions and pushes them into a Redis Sorted Set
- **Queue**: Redis Sorted Set orders tasks by priority score — lower score means higher priority
- **Consumer**: One or more worker processes pull tasks using `BZPOPMIN`, an atomic blocking operation that prevents race conditions
- **State**: Task status (`pending`, `retrying`, `done`, `failed`) is stored as Redis key-value pairs

## Features

- **Priority queue** — tasks are scheduled by priority using Redis Sorted Sets; high-priority tasks preempt lower-priority ones regardless of submission order
- **Atomic dispatch** — `BZPOPMIN` ensures each task is claimed by exactly one worker, eliminating race conditions under concurrent load
- **Automatic retry** — failed tasks are re-queued up to 3 times with their original priority preserved; permanently failed tasks are marked separately
- **Horizontal scaling** — add worker processes without any code changes; each worker independently connects to Redis
- **Prometheus metrics** — API exposes `tasks_submitted_total` on `:8000/metrics`; worker exposes `tasks_completed_total` and `tasks_failed_total` on `:8001/metrics`
- **Docker Compose** — one command to start Redis, API, and worker in isolated containers

## Tech Stack

- **Python** — core language
- **FastAPI** — REST API for task submission and status queries
- **Redis** — priority queue (Sorted Set) and task state storage (key-value)
- **Pydantic** — request validation
- **Prometheus Client** — metrics instrumentation
- **Docker Compose** — container orchestration

## Getting Started

**Prerequisites**: Docker Desktop installed and running

```bash
git clone https://github.com/ericzhu2024/pyqueue.git
cd pyqueue
docker-compose up --build
```

That's it. All three services start automatically.

## API

### Submit a task
```
POST /tasks
```
```json
{
  "data": {"name": "my task"},
  "priority": 1
}
```
Priority range: `1` (highest) to `10` (lowest). Defaults to `5`.

**Response:**
```json
{
  "task_id": "a3f2c1d4-...",
  "status": "pending",
  "priority": 1
}
```

### Query task status
```
GET /tasks/{task_id}
```
**Response:**
```json
{
  "task_id": "a3f2c1d4-...",
  "status": "done"
}
```

Possible statuses: `pending`, `retrying (1/3)`, `retrying (2/3)`, `retrying (3/3)`, `done`, `failed`

## Monitoring

| Endpoint | Description |
|----------|-------------|
| `http://localhost:8000/metrics` | API metrics (tasks submitted) |
| `http://localhost:8001/metrics` | Worker metrics (tasks completed, failed) |

## Key Design Decisions

**Why Redis BZPOPMIN instead of a simple list?**
`BZPOPMIN` is atomic — it pops the highest-priority task and returns it in a single operation. This means multiple workers can pull from the same queue simultaneously without any locking mechanism or risk of two workers processing the same task.

**Why separate API and worker processes?**
Decoupling producers and consumers means either side can scale independently. If task volume spikes, spin up more workers without touching the API. If request volume spikes, scale the API without touching workers.

**Why store retry count in Redis instead of in-memory?**
If a worker crashes mid-retry, the retry count survives in Redis. An in-memory counter would reset on crash, potentially causing a task to retry indefinitely.