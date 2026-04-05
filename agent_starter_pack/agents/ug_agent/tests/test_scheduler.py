"""Tests for the task scheduler."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.scheduler import TaskScheduler, parse_schedule


def test_parse_schedule():
    assert parse_schedule("every 5m") == 300
    assert parse_schedule("every 1h") == 3600
    assert parse_schedule("every 30s") == 30
    assert parse_schedule("daily") == 86400
    assert parse_schedule("hourly") == 3600


def test_add_task():
    scheduler = TaskScheduler()
    task = scheduler.add_task("test", "do something", "every 5m")
    assert task.name == "test"
    assert task.interval_seconds == 300


def test_due_tasks():
    scheduler = TaskScheduler()
    task = scheduler.add_task("test", "do something", "every 1s")
    # Task should be due immediately (last_run=0)
    due = scheduler.get_due_tasks()
    assert len(due) == 1


def test_remove_task():
    scheduler = TaskScheduler()
    scheduler.add_task("test", "do something", "every 5m")
    assert scheduler.remove_task("test")
    assert len(scheduler.list_tasks()) == 0


def test_status():
    scheduler = TaskScheduler()
    assert "No scheduled" in scheduler.get_status()
    scheduler.add_task("test", "do something", "every 5m")
    status = scheduler.get_status()
    assert "test" in status


if __name__ == "__main__":
    test_parse_schedule()
    test_add_task()
    test_due_tasks()
    test_remove_task()
    test_status()
    print("All scheduler tests passed!")
