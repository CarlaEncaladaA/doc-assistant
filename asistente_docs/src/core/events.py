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

    # AHORA ES SINCRÓNICO
    def publish(self, event: Dict[str, Any]) -> None:
        """Envía el evento a todos los suscriptores actuales."""
        for q in list(self._subscribers):
            try:
                q.put_nowait(event)
            except Exception:
                # Si un subscriber está roto, lo ignoramos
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