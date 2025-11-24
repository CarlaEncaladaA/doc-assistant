# src/core/events.py
import asyncio
from typing import Any, AsyncGenerator, Dict, List


class EventBus:
    """
    Bus simple para eventos SSE.
    - publish(event_dict)
    - subscribe() -> async generator
    """
    def __init__(self):
        self._subscribers: List[asyncio.Queue] = []

    async def publish(self, event: Dict[str, Any]):
        # manda el evento a todos los queues
        for q in list(self._subscribers):
            try:
                q.put_nowait(event)
            except Exception:
                pass

    async def subscribe(self) -> AsyncGenerator[Dict[str, Any], None]:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers.append(q)
        try:
            while True:
                event = await q.get()
                yield event
        finally:
            # remover al desconectar
            if q in self._subscribers:
                self._subscribers.remove(q)


# Singleton global
event_bus = EventBus()