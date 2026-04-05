"""Built-in tools for the autonomous agent."""

from __future__ import annotations

import datetime
import json
import os
import subprocess
from typing import Any

from app.tools.registry import ToolRegistry


def register_builtin_tools(registry: ToolRegistry) -> None:
    """Register all built-in tools with the registry."""

    @registry.register
    def shell_exec(command: str, timeout: int = 30) -> str:
        """Execute a shell command and return its output.

        command: The shell command to execute
        timeout: Timeout in seconds (default 30)
        """
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=os.getcwd(),
            )
            output = result.stdout
            if result.stderr:
                output += f"\nSTDERR: {result.stderr}"
            if result.returncode != 0:
                output += f"\nExit code: {result.returncode}"
            return output.strip() or "(no output)"
        except subprocess.TimeoutExpired:
            return f"Command timed out after {timeout}s"
        except Exception as e:
            return f"Error: {str(e)}"

    @registry.register
    def read_file(path: str) -> str:
        """Read the contents of a file.

        path: Path to the file to read
        """
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            return f"Error reading file: {e}"

    @registry.register
    def write_file(path: str, content: str) -> str:
        """Write content to a file, creating directories if needed.

        path: Path to the file to write
        content: Content to write to the file
        """
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return f"Successfully wrote {len(content)} bytes to {path}"
        except Exception as e:
            return f"Error writing file: {e}"

    @registry.register
    def list_directory(path: str = ".") -> str:
        """List files and directories at the given path.

        path: Directory path to list (default: current directory)
        """
        try:
            entries = os.listdir(path)
            result = []
            for entry in sorted(entries):
                full_path = os.path.join(path, entry)
                if os.path.isdir(full_path):
                    result.append(f"[DIR]  {entry}/")
                else:
                    size = os.path.getsize(full_path)
                    result.append(f"[FILE] {entry} ({size} bytes)")
            return "\n".join(result) or "(empty directory)"
        except Exception as e:
            return f"Error: {e}"

    @registry.register
    def web_search(query: str) -> str:
        """Search the web for information. Returns search results.

        query: The search query
        """
        # Placeholder - in production, connect to a real search API
        return f"[Web search for '{query}' - connect a search API (e.g., Google, Bing, Tavily) for real results]"

    @registry.register
    def http_request(url: str, method: str = "GET", body: str = "") -> str:
        """Make an HTTP request to a URL.

        url: The URL to request
        method: HTTP method (GET, POST, PUT, DELETE)
        body: Request body (for POST/PUT)
        """
        try:
            import urllib.request
            import urllib.error

            req = urllib.request.Request(url, method=method)
            if body and method in ("POST", "PUT"):
                req.data = body.encode("utf-8")
                req.add_header("Content-Type", "application/json")

            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read().decode("utf-8")
                return data[:5000]  # Limit response size
        except Exception as e:
            return f"HTTP request failed: {e}"

    @registry.register
    def get_current_time(timezone: str = "UTC") -> str:
        """Get the current date and time.

        timezone: Timezone name (e.g., 'UTC', 'US/Eastern')
        """
        from zoneinfo import ZoneInfo

        try:
            tz = ZoneInfo(timezone)
        except Exception:
            tz = ZoneInfo("UTC")
        now = datetime.datetime.now(tz)
        return now.strftime("%Y-%m-%d %H:%M:%S %Z")

    @registry.register
    def create_task(name: str, description: str, schedule: str = "") -> str:
        """Create a new task for the task scheduler.

        name: Name/identifier for the task
        description: What the task should do
        schedule: Optional cron-like schedule (e.g., 'every 5m', 'every 1h', 'daily')
        """
        return json.dumps({
            "status": "created",
            "task": {"name": name, "description": description, "schedule": schedule},
        })

    @registry.register
    def delegate_to_agent(agent_name: str, task: str) -> str:
        """Delegate a task to a sub-agent. The sub-agent will handle it autonomously.

        agent_name: Name of the sub-agent to delegate to (e.g., 'researcher', 'coder', 'analyst')
        task: Description of the task to delegate
        """
        # This is a marker - the orchestrator intercepts this and spawns a sub-agent
        return json.dumps({
            "status": "delegated",
            "agent": agent_name,
            "task": task,
        })

    @registry.register
    def python_exec(code: str) -> str:
        """Execute Python code and return the result.

        code: Python code to execute
        """
        try:
            # Capture output
            import io
            import contextlib

            stdout = io.StringIO()
            local_vars: dict[str, Any] = {}
            with contextlib.redirect_stdout(stdout):
                exec(code, {"__builtins__": __builtins__}, local_vars)  # noqa: S102
            output = stdout.getvalue()
            if "_result" in local_vars:
                output += f"\nResult: {local_vars['_result']}"
            return output.strip() or "(no output)"
        except Exception as e:
            return f"Python execution error: {e}"

    @registry.register
    def memory_store(key: str, value: str) -> str:
        """Store a value in the agent's persistent memory.

        key: The key to store under
        value: The value to store
        """
        return json.dumps({"status": "stored", "key": key})

    @registry.register
    def memory_retrieve(key: str) -> str:
        """Retrieve a value from the agent's persistent memory.

        key: The key to retrieve
        """
        return json.dumps({"status": "not_found", "key": key})
