"""Collect Telegram album messages that arrive as separate updates."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger("vinnytsia_monitor")

Ready = Callable[[tuple, list], Awaitable[None]]


class AlbumAssembler:
    """Emit one group after updates for that album stop arriving."""

    def __init__(self, delay_seconds: float, on_ready: Ready) -> None:
        if delay_seconds <= 0:
            raise ValueError("album delay must be positive")
        self._delay = delay_seconds
        self._on_ready = on_ready
        self._pending: dict[tuple, dict] = {}

    def add(self, key: tuple, message) -> None:
        entry = self._pending.get(key)
        if entry is None:
            entry = {"messages": [], "generation": 0, "task": None}
            self._pending[key] = entry
        entry["messages"].append(message)
        entry["generation"] += 1
        generation = entry["generation"]
        task = entry["task"]
        if task is not None:
            task.cancel()
        entry["task"] = asyncio.create_task(self._flush(key, generation))

    async def _flush(self, key: tuple, generation: int) -> None:
        try:
            await asyncio.sleep(self._delay)
        except asyncio.CancelledError:
            return

        entry = self._pending.get(key)
        if entry is None or entry["generation"] != generation:
            return
        self._pending.pop(key, None)
        messages = sorted(entry["messages"], key=lambda message: message.id)
        try:
            await self._on_ready(key, messages)
        except Exception:
            logger.exception("Failed to deliver grouped messages %s", key[1])
