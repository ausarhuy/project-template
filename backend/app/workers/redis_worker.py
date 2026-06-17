import asyncio
import json
import logging
import signal
import sys
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings
from app.utils.email import send_email

logger = logging.getLogger(__name__)


class RedisQueueRunner:
    """Consumes the Redis queue and routes each message to its handler."""

    def __init__(self, redis_url: str, queue_name: str = "tasks_queue") -> None:
        self.redis_url = redis_url
        self.queue_name = queue_name
        self._stop_event = asyncio.Event()
        self.redis = None

    def request_stop(self) -> None:
        logger.info("Stop requested; finishing in-flight work...")
        self._stop_event.set()

    async def run(self) -> None:
        """Main consumer loop."""
        self.redis = Redis.from_url(self.redis_url)
        logger.info("Worker connected to Redis queue=%s", self.queue_name)

        while not self._stop_event.is_set():
            try:
                # Wait for a task from the list (non-blocking chunk of 1s to respect stop_event)
                result = await self.redis.brpop(self.queue_name, timeout=1)
                if result:
                    _, payload = result
                    await self._process_message(payload.decode("utf-8"))
            except Exception as e:
                logger.error("Error receiving/processing task: %s", e)
                await asyncio.sleep(1)

        await self.redis.aclose()
        logger.info("Worker connection closed.")

    async def _process_message(self, raw_body: str) -> None:
        try:
            task_data = json.loads(raw_body)
            task_name = task_data.get("task")
            payload = task_data.get("payload", {})
            logger.info("Processing task: %s", task_name)

            if task_name == "send_email":
                await self._handle_send_email(payload)
            else:
                logger.warning("Unknown task type: %s", task_name)
        except Exception as e:
            logger.error("Failed to process message: %s", e)

    async def _handle_send_email(self, payload: dict[str, Any]) -> None:
        email_to = payload.get("email_to")
        subject = payload.get("subject")
        html_content = payload.get("html_content")

        if not email_to or not subject or not html_content:
            logger.error("Missing required email fields in payload: %s", payload)
            return

        import functools

        # Run email sending in a separate thread since send_email is synchronous
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            functools.partial(
                send_email,
                email_to=email_to,
                subject=subject,
                html_content=html_content,
            ),
        )
        logger.info("Email sent successfully to %s", email_to)


def _install_signal_handlers(
    runner: RedisQueueRunner, loop: asyncio.AbstractEventLoop
) -> None:
    def _handler(*_: Any) -> None:
        runner.request_stop()

    if sys.platform == "win32":
        signal.signal(signal.SIGINT, _handler)
        signal.signal(signal.SIGTERM, _handler)
        return
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, runner.request_stop)


async def _amain() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    )
    logger.info("Starting Redis worker with REDIS_URL=%s", settings.REDIS_URL)
    runner = RedisQueueRunner(settings.REDIS_URL)
    _install_signal_handlers(runner, asyncio.get_running_loop())
    await runner.run()
    logger.info("Worker exited cleanly.")


def main() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(_amain())


if __name__ == "__main__":
    main()
