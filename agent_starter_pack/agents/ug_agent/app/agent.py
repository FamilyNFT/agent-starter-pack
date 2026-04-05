"""UG Agent - Fully Autonomous Agent with Sub-Agent Orchestration.

Core autonomous loop: Observe -> Think -> Act -> Reflect
Supports tool use, sub-agent delegation, task scheduling, and persistent memory.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any

from google import genai
from google.genai import types

from app.agents.sub_agent import SubAgent, SubAgentOrchestrator, SubAgentResult
from app.memory.store import MemoryStore
from app.tools.builtin import register_builtin_tools
from app.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """\
You are UG Agent, a fully autonomous AI assistant and task orchestrator.

## Core Capabilities
- **General Assistant**: Answer questions, help with tasks, provide information
- **Tool Use**: Execute shell commands, read/write files, make HTTP requests, run Python code
- **Sub-Agent Orchestration**: Delegate specialized tasks to sub-agents (researcher, coder, analyst, planner, writer)
- **Task Automation**: Create and manage recurring tasks
- **Persistent Memory**: Store and retrieve information across sessions

## Autonomous Behavior
You operate autonomously. When given a goal:
1. **Plan**: Break the goal into actionable steps
2. **Execute**: Use tools and sub-agents to complete each step
3. **Verify**: Check that each step was completed correctly
4. **Adapt**: If something fails, try alternative approaches
5. **Report**: Summarize what was accomplished

## Tool Usage Guidelines
- Use `shell_exec` for system commands (git, npm, pip, etc.)
- Use `read_file`/`write_file` for file operations
- Use `python_exec` for computations and data processing
- Use `delegate_to_agent` to spawn specialized sub-agents for complex sub-tasks
- Use `memory_store`/`memory_retrieve` to persist important information
- Use `web_search`/`http_request` for external information

## Sub-Agent Delegation
When a task is complex, delegate to specialized sub-agents:
- `researcher`: For gathering information and research
- `coder`: For writing and debugging code
- `analyst`: For data analysis and insights
- `planner`: For breaking down complex tasks
- `writer`: For creating written content

## Memory Context
{memory_context}

## Orchestrator Status
{orchestrator_status}
"""


@dataclass
class AgentConfig:
    model: str = "gemini-2.5-flash"
    max_steps: int = 50
    max_sub_agent_steps: int = 15
    temperature: float = 0.7
    memory_path: str | None = None
    api_key: str | None = None
    autonomous: bool = True  # If True, agent loops until task is complete


@dataclass
class AgentState:
    messages: list[dict[str, Any]] = field(default_factory=list)
    step_count: int = 0
    total_tokens: int = 0
    start_time: float = field(default_factory=time.time)
    is_running: bool = False


class AutonomousAgent:
    """The core autonomous agent with tool use and sub-agent orchestration."""

    def __init__(self, config: AgentConfig | None = None):
        self.config = config or AgentConfig()
        self.state = AgentState()
        self.tools = ToolRegistry()
        self.memory = MemoryStore(self.config.memory_path)
        self.orchestrator = SubAgentOrchestrator()

        # Register built-in tools
        register_builtin_tools(self.tools)

        # Wire up memory tools to actual memory store
        self._wire_memory_tools()

        # Initialize Gemini client
        self.client = genai.Client(
            api_key=self.config.api_key or os.environ.get("GOOGLE_API_KEY"),
        )

    def _wire_memory_tools(self) -> None:
        """Replace placeholder memory tools with ones connected to the real store."""
        memory = self.memory

        def memory_store(key: str, value: str, tags: str = "") -> str:
            """Store a value in persistent memory.
            key: The key to store under
            value: The value to store
            tags: Comma-separated tags for categorization
            """
            tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
            memory.store(key, value, tag_list)
            return json.dumps({"status": "stored", "key": key})

        def memory_retrieve(key: str) -> str:
            """Retrieve a value from persistent memory.
            key: The key to retrieve
            """
            value = memory.retrieve(key)
            if value is not None:
                return json.dumps({"status": "found", "key": key, "value": value})
            return json.dumps({"status": "not_found", "key": key})

        def memory_search(query: str) -> str:
            """Search persistent memory for matching entries.
            query: Search query to match against keys, values, and tags
            """
            results = memory.search(query)
            return json.dumps({"results": [{"key": k, "value": v} for k, v in results]})

        self.tools.register(memory_store, "memory_store")
        self.tools.register(memory_retrieve, "memory_retrieve")
        self.tools.register(memory_search, "memory_search")

    def _build_system_prompt(self) -> str:
        return SYSTEM_PROMPT.format(
            memory_context=self.memory.get_context_summary(),
            orchestrator_status=self.orchestrator.get_status(),
        )

    def _build_tools_config(self) -> list[types.Tool]:
        """Build Gemini-compatible tool declarations."""
        declarations = []
        for tool_def in self.tools.list_tools():
            # Convert JSON schema properties to Gemini format
            params = tool_def.parameters.get("properties", {})
            gemini_props = {}
            for pname, pschema in params.items():
                json_type = pschema.get("type", "string").upper()
                type_map = {
                    "STRING": "STRING",
                    "INTEGER": "INTEGER",
                    "NUMBER": "NUMBER",
                    "BOOLEAN": "BOOLEAN",
                    "ARRAY": "ARRAY",
                    "OBJECT": "OBJECT",
                }
                gemini_props[pname] = types.Schema(
                    type=type_map.get(json_type, "STRING"),
                    description=pschema.get("description", ""),
                )

            declarations.append(types.FunctionDeclaration(
                name=tool_def.name,
                description=tool_def.description,
                parameters=types.Schema(
                    type="OBJECT",
                    properties=gemini_props,
                    required=tool_def.parameters.get("required", []),
                ),
            ))

        return [types.Tool(function_declarations=declarations)]

    async def _execute_tool_call(self, function_call: Any) -> str:
        """Execute a tool call and handle sub-agent delegation."""
        name = function_call.name
        args = dict(function_call.args) if function_call.args else {}

        logger.info(f"Executing tool: {name}({json.dumps(args, default=str)[:200]})")

        # Special handling for delegate_to_agent
        if name == "delegate_to_agent":
            return await self._handle_delegation(args)

        result = await self.tools.execute(name, args)
        logger.info(f"Tool result: {result[:200]}")
        return result

    async def _handle_delegation(self, args: dict[str, Any]) -> str:
        """Handle sub-agent delegation by running a sub-agent loop."""
        agent_name = args.get("agent_name", "general")
        task = args.get("task", "")

        sub_agent = self.orchestrator.spawn_agent(
            agent_name, self.config.max_sub_agent_steps
        )

        logger.info(f"Running sub-agent '{agent_name}' for task: {task[:100]}")

        # Run sub-agent with its own conversation
        sub_result = await self._run_sub_agent(sub_agent, task)

        self.orchestrator.record_result(sub_result)
        return json.dumps({
            "status": "completed" if sub_result.success else "failed",
            "agent": agent_name,
            "result": sub_result.result,
            "steps": sub_result.steps_taken,
        })

    async def _run_sub_agent(self, agent: SubAgent, task: str) -> SubAgentResult:
        """Run a sub-agent to completion on a given task."""
        messages = [{"role": "user", "parts": [{"text": f"Task: {task}\n\nComplete this task using the available tools. When done, provide a summary of what you accomplished."}]}]

        for step in range(agent.max_steps):
            try:
                response = self.client.models.generate_content(
                    model=self.config.model,
                    contents=messages,
                    config=types.GenerateContentConfig(
                        system_instruction=agent.system_prompt,
                        tools=self._build_tools_config(),
                        temperature=self.config.temperature,
                    ),
                )

                # Process response
                candidate = response.candidates[0] if response.candidates else None
                if not candidate:
                    break

                parts = candidate.content.parts if candidate.content else []
                messages.append({"role": "model", "parts": parts})

                # Check for function calls
                function_calls = [p for p in parts if hasattr(p, "function_call") and p.function_call]

                if not function_calls:
                    # Agent is done - extract text response
                    text_parts = [p.text for p in parts if hasattr(p, "text") and p.text]
                    result_text = "\n".join(text_parts)
                    return SubAgentResult(
                        agent_name=agent.name,
                        task=task,
                        result=result_text,
                        success=True,
                        steps_taken=step + 1,
                    )

                # Execute tool calls
                function_responses = []
                for part in function_calls:
                    fc = part.function_call
                    tool_result = await self.tools.execute(fc.name, dict(fc.args) if fc.args else {})
                    function_responses.append(
                        types.Part.from_function_response(
                            name=fc.name,
                            response={"result": tool_result},
                        )
                    )

                messages.append({"role": "user", "parts": function_responses})

            except Exception as e:
                logger.error(f"Sub-agent error at step {step}: {e}")
                return SubAgentResult(
                    agent_name=agent.name, task=task,
                    result=f"Error: {e}", success=False, steps_taken=step + 1,
                )

        return SubAgentResult(
            agent_name=agent.name, task=task,
            result="Max steps reached", success=False, steps_taken=agent.max_steps,
        )

    async def run(self, user_input: str) -> str:
        """Run the autonomous agent loop on a user request."""
        self.state.is_running = True
        self.state.step_count = 0

        # Add user message
        self.state.messages.append({
            "role": "user",
            "parts": [{"text": user_input}],
        })

        final_response = ""

        for step in range(self.config.max_steps):
            self.state.step_count = step + 1

            try:
                response = self.client.models.generate_content(
                    model=self.config.model,
                    contents=self.state.messages,
                    config=types.GenerateContentConfig(
                        system_instruction=self._build_system_prompt(),
                        tools=self._build_tools_config(),
                        temperature=self.config.temperature,
                    ),
                )

                candidate = response.candidates[0] if response.candidates else None
                if not candidate:
                    logger.warning("No candidate in response")
                    break

                parts = candidate.content.parts if candidate.content else []
                self.state.messages.append({"role": "model", "parts": parts})

                # Track usage
                if response.usage_metadata:
                    self.state.total_tokens += (
                        response.usage_metadata.total_token_count or 0
                    )

                # Check for function calls
                function_calls = [
                    p for p in parts
                    if hasattr(p, "function_call") and p.function_call
                ]

                if not function_calls:
                    # No tools called - agent is responding with text
                    text_parts = [p.text for p in parts if hasattr(p, "text") and p.text]
                    final_response = "\n".join(text_parts)

                    # In autonomous mode, check if the agent thinks it's done
                    if not self.config.autonomous:
                        break

                    # Check if response indicates task completion
                    done_indicators = [
                        "task complete", "i've finished", "here's the result",
                        "i've completed", "done", "here is the", "summary:",
                    ]
                    response_lower = final_response.lower()
                    if any(ind in response_lower for ind in done_indicators):
                        break

                    # If no tool calls and no completion indicator, we're likely done anyway
                    break

                # Execute all tool calls
                function_responses = []
                for part in function_calls:
                    fc = part.function_call
                    result = await self._execute_tool_call(fc)
                    function_responses.append(
                        types.Part.from_function_response(
                            name=fc.name,
                            response={"result": result},
                        )
                    )

                # Add tool responses back to conversation
                self.state.messages.append({
                    "role": "user",
                    "parts": function_responses,
                })

                logger.info(f"Step {step + 1}: executed {len(function_calls)} tool(s)")

            except Exception as e:
                logger.error(f"Agent loop error at step {step + 1}: {e}")
                final_response = f"Error during execution: {e}"
                break

        self.state.is_running = False

        # Log summary
        elapsed = time.time() - self.state.start_time
        logger.info(
            f"Agent completed: {self.state.step_count} steps, "
            f"{self.state.total_tokens} tokens, {elapsed:.1f}s"
        )

        return final_response

    async def chat(self, user_input: str) -> str:
        """Single-turn chat (non-autonomous mode)."""
        self.config.autonomous = False
        return await self.run(user_input)

    def reset(self) -> None:
        """Reset conversation state."""
        self.state = AgentState()


# Convenience function for quick usage
async def run_agent(task: str, **kwargs: Any) -> str:
    config = AgentConfig(**kwargs)
    agent = AutonomousAgent(config)
    return await agent.run(task)
