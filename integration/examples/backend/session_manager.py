"""Reference in-memory simulation session manager with sequence ring buffer."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ManagedSession:
    session_id: str
    scenario_id: str
    status: str = "initialized"
    seq: int = 0
    event_buffer: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=500))

    def next_seq(self) -> int:
        self.seq += 1
        return self.seq

    def record_event(self, event: dict[str, Any]) -> None:
        self.event_buffer.append(event)

    def events_after(self, last_seq: int) -> list[dict[str, Any]] | None:
        """Return buffered events with seq > last_seq, or None if evicted (send full snapshot)."""
        if not self.event_buffer:
            return []
        oldest = self.event_buffer[0]["seq"]
        if last_seq < oldest - 1:
            return None  # Caller must emit full snapshot to resync client
        return [ev for ev in self.event_buffer if ev["seq"] > last_seq]
