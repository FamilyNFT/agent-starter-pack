#!/usr/bin/env python3
"""UG Agent - Fully Autonomous Agent & Sub-Agent Orchestrator.

Usage:
    python main.py                     # Interactive chat mode
    python main.py --task "do X"       # Run a single task autonomously
    python main.py --server            # Run as HTTP API server
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys

from dotenv import load_dotenv

load_dotenv()

# Add app directory to path
sys.path.insert(0, os.path.dirname(__file__))

from app.agent import AgentConfig, AutonomousAgent
from app.scheduler import TaskScheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ug_agent")


def print_banner() -> None:
    print(
        """
╔══════════════════════════════════════════════╗
║           UG Agent v1.0                      ║
║   Fully Autonomous Agent & Orchestrator      ║
╠══════════════════════════════════════════════╣
║  Commands:                                   ║
║    /tools    - List available tools           ║
║    /agents   - Show sub-agent roles           ║
║    /memory   - Show stored memories           ║
║    /tasks    - Show scheduled tasks            ║
║    /reset    - Reset conversation              ║
║    /quit     - Exit                            ║
╚══════════════════════════════════════════════╝
"""
    )


async def interactive_mode(agent: AutonomousAgent) -> None:
    """Run the agent in interactive chat mode."""
    print_banner()

    try:
        from rich.console import Console
        from rich.markdown import Markdown

        console = Console()
        use_rich = True
    except ImportError:
        console = None
        use_rich = False

    while True:
        try:
            user_input = input("\n🧑 You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        # Handle commands
        if user_input.startswith("/"):
            cmd = user_input.lower().split()[0]
            if cmd == "/quit" or cmd == "/exit":
                print("Goodbye!")
                break
            elif cmd == "/tools":
                print("\n📦 Available tools:")
                for t in agent.tools.list_tools():
                    print(f"  • {t.name}: {t.description[:80]}")
            elif cmd == "/agents":
                print("\n🤖 Available sub-agent roles:")
                for role, desc in agent.orchestrator.get_available_roles().items():
                    print(f"  • {role}: {desc}")
            elif cmd == "/memory":
                print(f"\n🧠 {agent.memory.get_context_summary()}")
            elif cmd == "/tasks":
                print(f"\n📋 (Task scheduler available in server mode)")
            elif cmd == "/reset":
                agent.reset()
                print("🔄 Conversation reset.")
            else:
                print(f"Unknown command: {cmd}")
            continue

        # Run the agent
        print("\n🤖 UG Agent: ", end="", flush=True)
        try:
            response = await agent.run(user_input)
            if use_rich and console:
                console.print(Markdown(response))
            else:
                print(response)
        except Exception as e:
            print(f"\n❌ Error: {e}")
            logger.exception("Agent error")


async def run_task(agent: AutonomousAgent, task: str) -> None:
    """Run a single task autonomously."""
    logger.info(f"Running task: {task}")
    result = await agent.run(task)
    print(f"\n📋 Result:\n{result}")


async def run_server(agent: AutonomousAgent, host: str = "0.0.0.0", port: int = 8080) -> None:
    """Run as a simple HTTP API server."""
    from http.server import HTTPServer, BaseHTTPRequestHandler

    scheduler = TaskScheduler()

    class AgentHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")

            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                self._respond(400, {"error": "Invalid JSON"})
                return

            if self.path == "/chat":
                message = data.get("message", "")
                if not message:
                    self._respond(400, {"error": "Missing 'message' field"})
                    return
                result = asyncio.run(agent.run(message))
                self._respond(200, {
                    "response": result,
                    "steps": agent.state.step_count,
                    "tokens": agent.state.total_tokens,
                })

            elif self.path == "/task":
                task_desc = data.get("task", "")
                schedule = data.get("schedule", "")
                name = data.get("name", f"task_{len(scheduler.list_tasks())}")
                if schedule:
                    scheduler.add_task(name, task_desc, schedule)
                    self._respond(200, {"status": "scheduled", "name": name})
                else:
                    result = asyncio.run(agent.run(task_desc))
                    self._respond(200, {"result": result})

            elif self.path == "/reset":
                agent.reset()
                self._respond(200, {"status": "reset"})

            else:
                self._respond(404, {"error": "Not found"})

        def do_GET(self):
            if self.path == "/health":
                self._respond(200, {"status": "ok", "model": agent.config.model})
            elif self.path == "/tools":
                tools = [{"name": t.name, "description": t.description} for t in agent.tools.list_tools()]
                self._respond(200, {"tools": tools})
            elif self.path == "/agents":
                self._respond(200, {"roles": agent.orchestrator.get_available_roles()})
            elif self.path == "/memory":
                self._respond(200, {"keys": agent.memory.list_keys()})
            else:
                self._respond(404, {"error": "Not found"})

        def _respond(self, code: int, data: dict) -> None:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode("utf-8"))

        def log_message(self, format, *args):
            logger.info(f"HTTP: {format % args}")

    server = HTTPServer((host, port), AgentHandler)
    logger.info(f"UG Agent server running on http://{host}:{port}")
    print(f"🚀 UG Agent server running on http://{host}:{port}")
    print(f"   POST /chat     - Send a message")
    print(f"   POST /task     - Run/schedule a task")
    print(f"   GET  /health   - Health check")
    print(f"   GET  /tools    - List tools")
    print(f"   GET  /agents   - List sub-agent roles")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
        print("\nServer stopped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="UG Agent - Autonomous AI Agent")
    parser.add_argument("--task", type=str, help="Run a single task autonomously")
    parser.add_argument("--server", action="store_true", help="Run as HTTP API server")
    parser.add_argument("--port", type=int, default=8080, help="Server port (default: 8080)")
    parser.add_argument("--model", type=str, default="gemini-2.5-flash", help="Model to use")
    parser.add_argument("--max-steps", type=int, default=50, help="Max autonomous steps")
    parser.add_argument("--temperature", type=float, default=0.7, help="Generation temperature")
    parser.add_argument("--api-key", type=str, help="Google API key (or set GOOGLE_API_KEY env)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    config = AgentConfig(
        model=args.model,
        max_steps=args.max_steps,
        temperature=args.temperature,
        api_key=args.api_key,
    )

    agent = AutonomousAgent(config)

    if args.task:
        asyncio.run(run_task(agent, args.task))
    elif args.server:
        asyncio.run(run_server(agent, port=args.port))
    else:
        asyncio.run(interactive_mode(agent))


if __name__ == "__main__":
    main()
