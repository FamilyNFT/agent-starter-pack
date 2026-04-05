"""Task scheduler for recurring autonomous tasks."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine

logger = logging.getLogger(__name__)


@dataclass
class ScheduledTask:
    name: str
    description: str
    interval_seconds: float
    last_run: float = 0.0
    run_count: int = 0
    enabled: bool = True
    last_result: str = ""

    @property
    def next_run(self) -> float:
        return self.last_run + self.interval_seconds

    @property
    def is_due(self) -> bool:
        return self.enabled and time.time() >= self.next_run


def parse_schedule(schedule: str) -> float:
    """Parse a human-readable schedule into seconds.

    Examples: 'every 5m', 'every 1h', 'every 30s', 'daily', 'hourly'
    """
    schedule = schedule.lower().strip()

    if schedule == "daily":
        return 86400
    if schedule == "hourly":
        return 3600

    match = re.match(r"(?:every\s+)?(\d+)\s*(s|sec|m|min|h|hr|hour|d|day)", schedule)
    if match:
        value = int(match.group(1))
        unit = match.group(2)
        multipliers = {"s": 1, "sec": 1, "m": 60, "min": 60, "h": 3600, "hr": 3600, "hour": 3600, "d": 86400, "day": 86400}
        return value * multipliers.get(unit, 60)

    return 300  # Default: 5 minutes


class TaskScheduler:
    """Manages recurring tasks that the agent executes autonomously."""

    def __init__(self):
        self._tasks: dict[str, ScheduledTask] = {}
        self._running = False

    def add_task(self, name: str, description: str, schedule: str) -> ScheduledTask:
        interval = parse_schedule(schedule)
        task = ScheduledTask(
            name=name,
            description=description,
            interval_seconds=interval,
        )
        self._tasks[name] = task
        logger.info(f"Scheduled task '{name}' every {interval}s")
        return task

    def remove_task(self, name: str) -> bool:
        if name in self._tasks:
            del self._tasks[name]
            return True
        return False

    def list_tasks(self) -> list[ScheduledTask]:
        return list(self._tasks.values())

    def get_due_tasks(self) -> list[ScheduledTask]:
        return [t for t in self._tasks.values() if t.is_due]

    async def run_loop(
        self,
        executor: Callable[[str], Coroutine[Any, Any, str]],
        check_interval: float = 10.0,
    ) -> None:
        """Run the scheduler loop, executing due tasks via the provided executor."""
        self._running = True
        logger.info("Task scheduler started")

        while self._running:
            due_tasks = self.get_due_tasks()
            for task in due_tasks:
                logger.info(f"Executing scheduled task: {task.name}")
                try:
                    result = await executor(
                        f"Execute scheduled task '{task.name}': {task.description}"
                    )
                    task.last_result = result
                    task.run_count += 1
                    task.last_run = time.time()
                    logger.info(f"Task '{task.name}' completed (run #{task.run_count})")
                except Exception as e:
                    logger.error(f"Task '{task.name}' failed: {e}")
                    task.last_result = f"Error: {e}"
                    task.last_run = time.time()

            await asyncio.sleep(check_interval)

    def stop(self) -> None:
        self._running = False

    def get_status(self) -> str:
        if not self._tasks:
            return "No scheduled tasks."
        lines = ["Scheduled tasks:"]
        for task in self._tasks.values():
            status = "enabled" if task.enabled else "disabled"
            lines.append(
                f"  - {task.name} [{status}]: every {task.interval_seconds}s "
                f"(runs: {task.run_count})"
            )
        return "\n".join(lines)
