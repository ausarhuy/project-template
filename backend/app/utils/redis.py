import json
import logging
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)


async def enqueue_task(
    task_name: str, payload: dict[str, Any], queue_name: str = "tasks_queue"
) -> None:
    """Enqueue a task to the Redis task queue."""
    redis_client = Redis.from_url(settings.REDIS_URL)
    try:
        task_data = {
            "task": task_name,
            "payload": payload,
        }
        serialized = json.dumps(task_data)
        await redis_client.lpush(queue_name, serialized)
        logger.info("Enqueued task %s to queue %s", task_name, queue_name)
    except Exception as e:
        logger.error("Failed to enqueue task %s: %s", task_name, e)
    finally:
        await redis_client.aclose()
