"""Tests for the memory store."""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.memory.store import MemoryStore


def test_store_and_retrieve():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        store = MemoryStore(persist_path=path)
        store.store("test_key", "test_value")
        assert store.retrieve("test_key") == "test_value"
    finally:
        os.unlink(path)


def test_persistence():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        store1 = MemoryStore(persist_path=path)
        store1.store("persistent", "data")

        store2 = MemoryStore(persist_path=path)
        assert store2.retrieve("persistent") == "data"
    finally:
        os.unlink(path)


def test_search():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        store = MemoryStore(persist_path=path)
        store.store("api_key_info", "use env vars for api keys")
        store.store("deployment_notes", "deploy to cloud run")

        results = store.search("api")
        assert len(results) >= 1
        assert any("api" in k.lower() for k, _ in results)
    finally:
        os.unlink(path)


def test_tags():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        store = MemoryStore(persist_path=path)
        store.store("project_info", "UG Agent project", tags=["project", "important"])

        results = store.search("project")
        assert len(results) >= 1
    finally:
        os.unlink(path)


def test_delete():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        store = MemoryStore(persist_path=path)
        store.store("to_delete", "value")
        assert store.retrieve("to_delete") == "value"
        assert store.delete("to_delete")
        assert store.retrieve("to_delete") is None
    finally:
        os.unlink(path)


def test_context_summary():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        store = MemoryStore(persist_path=path)
        assert "No memories" in store.get_context_summary()
        store.store("key1", "value1")
        summary = store.get_context_summary()
        assert "key1" in summary
    finally:
        os.unlink(path)


if __name__ == "__main__":
    test_store_and_retrieve()
    test_persistence()
    test_search()
    test_tags()
    test_delete()
    test_context_summary()
    print("All memory tests passed!")
