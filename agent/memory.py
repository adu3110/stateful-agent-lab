"""
Typed memory store for agents.

Instead of appending every observation to the transcript,
the agent writes structured records here. The context window
gets a compressed view; the full store is available for retrieval.
"""

from __future__ import annotations
import time
from dataclasses import dataclass, field
from typing import Any, Literal


Confidence = Literal["high", "medium", "low"]


@dataclass
class MemoryEntry:
    entity: str
    field: str
    value: Any
    confidence: Confidence
    source: str               # e.g. "tool:get_account@step_4"
    step_created: int
    step_updated: int
    ttl_steps: int | None = None   # None = no expiry

    @property
    def is_expired(self, current_step: int = 0) -> bool:
        if self.ttl_steps is None:
            return False
        return current_step - self.step_created >= self.ttl_steps

    def as_context_line(self) -> str:
        return f"{self.entity}.{self.field} = {self.value!r} [{self.confidence}, step {self.step_updated}]"


class MemoryStore:
    """
    Typed key-value store keyed by (entity, field).

    Each entry can be updated, expired, or retrieved by relevance.
    """

    def __init__(self):
        self._store: dict[tuple[str, str], MemoryEntry] = {}
        self._current_step = 0

    def tick(self) -> None:
        self._current_step += 1

    def write(
        self,
        entity: str,
        field: str,
        value: Any,
        confidence: Confidence,
        source: str,
        ttl_steps: int | None = None,
    ) -> MemoryEntry:
        key = (entity, field)
        if key in self._store:
            entry = self._store[key]
            entry.value = value
            entry.confidence = confidence
            entry.source = source
            entry.step_updated = self._current_step
        else:
            entry = MemoryEntry(
                entity=entity,
                field=field,
                value=value,
                confidence=confidence,
                source=source,
                step_created=self._current_step,
                step_updated=self._current_step,
                ttl_steps=ttl_steps,
            )
            self._store[key] = entry
        return entry

    def read(self, entity: str, field: str) -> MemoryEntry | None:
        return self._store.get((entity, field))

    def retrieve(self, query: str, top_k: int = 5) -> list[MemoryEntry]:
        """Simple keyword-overlap retrieval over entity and field names."""
        query_words = set(query.lower().split())
        scored = []
        for (entity, field), entry in self._store.items():
            if entry.is_expired:
                continue
            entry_words = set(f"{entity} {field}".lower().split())
            score = len(query_words & entry_words)
            if score > 0:
                scored.append((score, entry))
        scored.sort(key=lambda x: (-x[0], -x[1].step_updated))
        return [e for _, e in scored[:top_k]]

    def context_summary(self, max_entries: int = 10) -> str:
        """Render a compact view of recent high-confidence memory for the context window."""
        entries = sorted(
            (e for e in self._store.values() if not e.is_expired),
            key=lambda e: (-["low", "medium", "high"].index(e.confidence), -e.step_updated),
        )[:max_entries]
        if not entries:
            return "(no memory)"
        return "\n".join(e.as_context_line() for e in entries)

    def expire_old(self) -> int:
        expired = [
            k for k, e in self._store.items()
            if e.ttl_steps and self._current_step - e.step_created >= e.ttl_steps
        ]
        for k in expired:
            del self._store[k]
        return len(expired)

    def all_entries(self) -> list[MemoryEntry]:
        return list(self._store.values())
