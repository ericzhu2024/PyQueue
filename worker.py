# worker.py
import time
import random
import redis
from prometheus_client import Counter, start_http_server

tasks_completed = Counter('tasks_completed_total', 'Total tasks completed')
tasks_failed = Counter('tasks_failed_total', 'Total tasks permanently failed')

import os
r = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), port=6379, decode_responses=True)

def process(task_id, priority):
    print(f"processing task {task_id}, priority {priority}")
    time.sleep(2)
    if random.random() < 0.5:
        raise Exception("random failure")

def worker():
    start_http_server(8001)
    print("worker started, waiting for tasks...")
    while True:
        try:
            result = r.bzpopmin("task_queue")
            if result:
                _, task_id, priority = result
                try:
                    process(task_id, priority)
                    r.set(task_id, "done")
                    r.delete(f"{task_id}:retries")
                    tasks_completed.inc()
                except Exception as e:
                    retries = int(r.get(f"{task_id}:retries") or 0)
                    if retries < 3:
                        r.incr(f"{task_id}:retries")
                        r.zadd("task_queue", {task_id: priority})
                        r.set(task_id, f"retrying ({retries + 1}/3)")
                        print(f"task {task_id} failed, retrying {retries + 1}/3")
                    else:
                        r.set(task_id, "failed")
                        r.delete(f"{task_id}:retries")
                        tasks_failed.inc()
                        print(f"task {task_id} permanently failed: {e}")
        except redis.exceptions.ConnectionError:
            print("Redis not ready, retrying in 2 seconds...")
            time.sleep(2)

if __name__ == "__main__":
    try:
        worker()
    except KeyboardInterrupt:
        print("worker stopped")