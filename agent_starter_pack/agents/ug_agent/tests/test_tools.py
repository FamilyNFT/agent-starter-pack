"""Tests for the tool registry and built-in tools."""

import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.tools.registry import ToolRegistry
from app.tools.builtin import register_builtin_tools


def test_tool_registration():
    registry = ToolRegistry()

    def greet(name: str) -> str:
        """Say hello to someone.
        name: The person's name
        """
        return f"Hello, {name}!"

    registry.register(greet)
    assert registry.get("greet") is not None
    assert registry.get("greet").name == "greet"


def test_tool_execution():
    registry = ToolRegistry()

    def add(a: int, b: int) -> str:
        """Add two numbers.
        a: First number
        b: Second number
        """
        return str(int(a) + int(b))

    registry.register(add)
    result = asyncio.run(registry.execute("add", {"a": 2, "b": 3}))
    assert result == "5"


def test_unknown_tool():
    registry = ToolRegistry()
    result = asyncio.run(registry.execute("nonexistent", {}))
    assert "error" in result.lower()


def test_builtin_tools():
    registry = ToolRegistry()
    register_builtin_tools(registry)

    tool_names = [t.name for t in registry.list_tools()]
    assert "shell_exec" in tool_names
    assert "read_file" in tool_names
    assert "write_file" in tool_names
    assert "python_exec" in tool_names
    assert "get_current_time" in tool_names


def test_tool_schemas():
    registry = ToolRegistry()

    def example(query: str, limit: int = 10) -> str:
        """Search for something.
        query: The search query
        limit: Max results
        """
        return query

    registry.register(example)
    schemas = registry.schemas()
    assert len(schemas) == 1
    assert schemas[0]["function"]["name"] == "example"
    assert "query" in schemas[0]["function"]["parameters"]["properties"]


def test_python_exec_tool():
    registry = ToolRegistry()
    register_builtin_tools(registry)

    result = asyncio.run(registry.execute("python_exec", {"code": "print(2 + 2)"}))
    assert "4" in result


def test_get_current_time_tool():
    registry = ToolRegistry()
    register_builtin_tools(registry)

    result = asyncio.run(registry.execute("get_current_time", {"timezone": "UTC"}))
    assert "UTC" in result


if __name__ == "__main__":
    test_tool_registration()
    test_tool_execution()
    test_unknown_tool()
    test_builtin_tools()
    test_tool_schemas()
    test_python_exec_tool()
    test_get_current_time_tool()
    print("All tests passed!")
