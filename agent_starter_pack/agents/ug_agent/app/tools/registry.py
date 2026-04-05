"""Extensible tool registry for the autonomous agent."""

from __future__ import annotations

import inspect
import json
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable

    def to_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class ToolRegistry:
    _tools: dict[str, ToolDefinition] = field(default_factory=dict)

    def register(self, func: Callable, name: str | None = None, description: str | None = None) -> ToolDefinition:
        tool_name = name or func.__name__
        tool_desc = description or (func.__doc__ or "").strip()

        params = _extract_parameters(func)
        tool_def = ToolDefinition(
            name=tool_name,
            description=tool_desc,
            parameters=params,
            func=func,
        )
        self._tools[tool_name] = tool_def
        return tool_def

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def schemas(self) -> list[dict[str, Any]]:
        return [t.to_schema() for t in self._tools.values()]

    async def execute(self, name: str, arguments: dict[str, Any]) -> str:
        tool_def = self._tools.get(name)
        if not tool_def:
            return json.dumps({"error": f"Unknown tool: {name}"})
        try:
            result = tool_def.func(**arguments)
            if inspect.isawaitable(result):
                result = await result
            if isinstance(result, str):
                return result
            return json.dumps(result, default=str)
        except Exception as e:
            return json.dumps({"error": f"Tool {name} failed: {str(e)}"})


def _extract_parameters(func: Callable) -> dict[str, Any]:
    sig = inspect.signature(func)
    hints = func.__annotations__ if hasattr(func, "__annotations__") else {}

    properties = {}
    required = []

    for param_name, param in sig.parameters.items():
        if param_name in ("self", "cls"):
            continue

        param_type = hints.get(param_name, str)
        json_type = _python_type_to_json(param_type)

        prop: dict[str, Any] = {"type": json_type}

        # Extract param description from docstring
        doc = func.__doc__ or ""
        for line in doc.split("\n"):
            stripped = line.strip()
            if stripped.startswith(f"{param_name}:") or stripped.startswith(f"{param_name} "):
                prop["description"] = stripped.split(":", 1)[-1].strip()
                break

        properties[param_name] = prop

        if param.default is inspect.Parameter.empty:
            required.append(param_name)

    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def _python_type_to_json(t: type) -> str:
    mapping = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}
    return mapping.get(t, "string")


def tool(name: str | None = None, description: str | None = None):
    """Decorator to mark a function as a tool."""

    def decorator(func: Callable) -> Callable:
        func._tool_name = name or func.__name__
        func._tool_description = description or (func.__doc__ or "").strip()
        return func

    return decorator
