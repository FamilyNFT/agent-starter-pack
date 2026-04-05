"""Persistent memory store for the autonomous agent."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MemoryEntry:
    key: str
    value: Any
    created_at: float
    updated_at: float
    access_count: int = 0
    tags: list[str] = field(default_factory=list)


class MemoryStore:
    """Key-value memory with persistence, tagging, and search."""

    def __init__(self, persist_path: str | None = None):
        self._store: dict[str, MemoryEntry] = {}
        self._persist_path = persist_path or os.path.expanduser("~/.ug_agent/memory.json")
        self._load()

    def store(self, key: str, value: Any, tags: list[str] | None = None) -> None:
        now = time.time()
        if key in self._store:
            entry = self._store[key]
            entry.value = value
            entry.updated_at = now
            if tags:
                entry.tags = list(set(entry.tags + tags))
        else:
            self._store[key] = MemoryEntry(
                key=key, value=value, created_at=now, updated_at=now, tags=tags or []
            )
        self._save()

    def retrieve(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry:
            entry.access_count += 1
            return entry.value
        return None

    def search(self, query: str) -> list[tuple[str, Any]]:
        results = []
        query_lower = query.lower()
        for key, entry in self._store.items():
            if query_lower in key.lower() or query_lower in str(entry.value).lower():
                results.append((key, entry.value))
            elif any(query_lower in tag.lower() for tag in entry.tags):
                results.append((key, entry.value))
        return results

    def list_keys(self) -> list[str]:
        return list(self._store.keys())

    def delete(self, key: str) -> bool:
        if key in self._store:
            del self._store[key]
            self._save()
            return True
        return False

    def get_context_summary(self, max_entries: int = 10) -> str:
        """Get a summary of recent/important memories for agent context."""
        entries = sorted(
            self._store.values(),
            key=lambda e: e.updated_at,
            reverse=True,
        )[:max_entries]

        if not entries:
            return "No memories stored yet."

        lines = ["Stored memories:"]
        for entry in entries:
            val_str = str(entry.value)[:200]
            lines.append(f"  - {entry.key}: {val_str}")
        return "\n".join(lines)

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._persist_path), exist_ok=True)
        data = {}
        for key, entry in self._store.items():
            data[key] = {
                "value": entry.value,
                "created_at": entry.created_at,
                "updated_at": entry.updated_at,
                "access_count": entry.access_count,
                "tags": entry.tags,
            }
        with open(self._persist_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)

    def _load(self) -> None:
        if not os.path.exists(self._persist_path):
            return
        try:
            with open(self._persist_path, encoding="utf-8") as f:
                data = json.load(f)
            for key, entry_data in data.items():
                self._store[key] = MemoryEntry(
                    key=key,
                    value=entry_data["value"],
                    created_at=entry_data.get("created_at", 0),
                    updated_at=entry_data.get("updated_at", 0),
                    access_count=entry_data.get("access_count", 0),
                    tags=entry_data.get("tags", []),
                )
        except (json.JSONDecodeError, KeyError):
            pass  # Start fresh if corrupted
