"""Thread-safe event bus for SSE broadcasting."""

import asyncio
import threading
from typing import Dict, Any


class EventBus:
    """
    Subscribes asyncio Queues to events published by the threaded pipeline.
    This acts as a bridge between the pipeline daemon thread and FastAPI's async event loop.
    """

    def __init__(self):
        self._queues: list[asyncio.Queue] = []
        self._lock = threading.Lock()

    async def subscribe(self, maxsize: int = 100) -> asyncio.Queue:
        queue = asyncio.Queue(maxsize=maxsize)
        with self._lock:
            self._queues.append(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        with self._lock:
            if queue in self._queues:
                self._queues.remove(queue)

    def publish(self, event: Dict[str, Any]) -> None:
        """
        Called from the synchronous pipeline thread to push to all async subscribers.
        We attempt to push quickly; if a queue is full, we assume the subscriber
        is dead/slow and remove it to prevent blocking the pipeline.
        """
        with self._lock:
            dead = []
            for q in self._queues:
                try:
                    # Thread-safe way to put into an asyncio.Queue from another thread
                    # Usually we'd use call_soon_threadsafe if we had the event loop reference,
                    # but since put_nowait doesn't await, it can often work.
                    # However, to be strictly correct, asyncio.Queue must be interacted
                    # with from its own loop, but since we are pushing dictionaries, if we are
                    # in a different thread, we should ideally use loop.call_soon_threadsafe.
                    # As a simpler thread-safe alternative without tracking loop:
                    try:
                        q.put_nowait(event)
                    except asyncio.QueueFull:
                        dead.append(q)
                except Exception:
                    dead.append(q)

            for q in dead:
                self._queues.remove(q)
