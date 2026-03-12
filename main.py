from prometheus_client import Counter, Gauge, make_asgi_app
from fastapi import FastAPI
import uuid
import redis
from pydantic import BaseModel
import os
r = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), port=6379, decode_responses=True)

class TaskRequest(BaseModel):
    data: dict
    priority: int = 5

tasks_submitted = Counter('tasks_submitted_total', 'Total tasks submitted')
tasks_completed = Counter('tasks_completed_total', 'Total tasks completed')
tasks_failed = Counter('tasks_failed_total', 'Total tasks permanently failed')

app = FastAPI()

metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)
@app.post("/tasks")
def submit_task(request: TaskRequest):
    task_id = str(uuid.uuid4())
    r.zadd("task_queue", {task_id: request.priority})  # Sorted Set
    r.set(task_id, "pending")
    tasks_submitted.inc()
    return {"task_id": task_id, "status": "pending", "priority": request.priority}

@app.get("/tasks/{task_id}")
def get_task(task_id: str):
    status = r.get(task_id)
    if status is None:
        return {"error": "task not found"}
    return {"task_id": task_id, "status": status}