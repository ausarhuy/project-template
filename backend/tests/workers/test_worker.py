import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.utils.redis import enqueue_task
from app.workers.redis_worker import RedisQueueRunner


@pytest.mark.asyncio
async def test_enqueue_task() -> None:
    # Arrange
    task_name = "test_task"
    payload = {"data": "value"}
    queue_name = "custom_queue"

    mock_redis = MagicMock()
    mock_redis.lpush = AsyncMock()
    mock_redis.aclose = AsyncMock()

    with patch(
        "app.utils.redis.Redis.from_url", return_value=mock_redis
    ) as mock_from_url:
        # Act
        await enqueue_task(task_name, payload, queue_name=queue_name)

        # Assert
        mock_from_url.assert_called_once()
        mock_redis.lpush.assert_called_once()
        call_args = mock_redis.lpush.call_args[0]
        assert call_args[0] == queue_name

        # Parse the serialized payload
        enqueued_payload = json.loads(call_args[1])
        assert enqueued_payload["task"] == task_name
        assert enqueued_payload["payload"] == payload

        mock_redis.aclose.assert_called_once()


@pytest.mark.asyncio
async def test_worker_processes_send_email_task() -> None:
    # Arrange
    runner = RedisQueueRunner(
        redis_url="redis://localhost:6379/0", queue_name="tasks_queue"
    )

    mock_redis = MagicMock()
    mock_redis.aclose = AsyncMock()

    # Create a serialized email payload
    task_data = {
        "task": "send_email",
        "payload": {
            "email_to": "recipient@example.com",
            "subject": "Welcome!",
            "html_content": "<p>Hello</p>",
        },
    }
    serialized = json.dumps(task_data).encode("utf-8")

    # Mock brpop to return the task and trigger stop
    async def mock_brpop(queue_name: str, _timeout: int) -> tuple[str, bytes]:
        runner.request_stop()
        return (queue_name, serialized)

    mock_redis.brpop = mock_brpop

    with patch(
        "app.workers.redis_worker.Redis.from_url", return_value=mock_redis
    ) as mock_from_url:
        with patch("app.workers.redis_worker.send_email") as mock_send_email:
            # Act
            await runner.run()

            # Assert
            mock_from_url.assert_called_once_with("redis://localhost:6379/0")
            mock_send_email.assert_called_once_with(
                email_to="recipient@example.com",
                subject="Welcome!",
                html_content="<p>Hello</p>",
            )
            mock_redis.aclose.assert_called_once()


@pytest.mark.asyncio
async def test_worker_ignores_unknown_task() -> None:
    # Arrange
    runner = RedisQueueRunner(
        redis_url="redis://localhost:6379/0", queue_name="tasks_queue"
    )

    mock_redis = MagicMock()
    mock_redis.aclose = AsyncMock()

    task_data = {"task": "unknown_task_type", "payload": {}}
    serialized = json.dumps(task_data).encode("utf-8")

    async def mock_brpop(queue_name: str, _timeout: int) -> tuple[str, bytes]:
        runner.request_stop()
        return (queue_name, serialized)

    mock_redis.brpop = mock_brpop

    with patch("app.workers.redis_worker.Redis.from_url", return_value=mock_redis):
        with patch("app.workers.redis_worker.send_email") as mock_send_email:
            # Act
            await runner.run()

            # Assert
            mock_send_email.assert_not_called()
            mock_redis.aclose.assert_called_once()
