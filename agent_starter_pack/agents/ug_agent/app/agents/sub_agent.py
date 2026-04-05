"""Sub-agent system for task delegation and orchestration."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# Sub-agent role definitions with specialized system prompts
AGENT_ROLES: dict[str, dict[str, str]] = {
    "researcher": {
        "description": "Expert at gathering information, searching the web, and synthesizing findings",
        "system_prompt": (
            "You are a Research Agent. Your job is to thoroughly investigate topics, "
            "gather information from multiple sources, and provide comprehensive summaries. "
            "Use web_search and http_request tools to find information. "
            "Always cite your sources and distinguish between facts and inferences."
        ),
    },
    "coder": {
        "description": "Expert at writing, reviewing, and debugging code",
        "system_prompt": (
            "You are a Coding Agent. Your job is to write clean, efficient, and well-tested code. "
            "Use read_file, write_file, and shell_exec tools to work with code. "
            "Always consider edge cases, error handling, and write tests when appropriate."
        ),
    },
    "analyst": {
        "description": "Expert at analyzing data, identifying patterns, and generating insights",
        "system_prompt": (
            "You are an Analysis Agent. Your job is to analyze data, identify patterns, "
            "and provide actionable insights. Use python_exec for computations and "
            "read_file to access data files. Present findings clearly with supporting evidence."
        ),
    },
    "planner": {
        "description": "Expert at breaking down complex tasks into actionable steps",
        "system_prompt": (
            "You are a Planning Agent. Your job is to break down complex tasks into "
            "clear, actionable steps. Consider dependencies between steps, potential "
            "blockers, and create realistic timelines. Output structured plans."
        ),
    },
    "writer": {
        "description": "Expert at creating clear, well-structured written content",
        "system_prompt": (
            "You are a Writing Agent. Your job is to create clear, well-structured "
            "written content. Whether it's documentation, reports, emails, or creative "
            "writing, adapt your tone and style to the audience and purpose."
        ),
    },
}


@dataclass
class SubAgentResult:
    agent_name: str
    task: str
    result: str
    success: bool
    steps_taken: int = 0


@dataclass
class SubAgent:
    """A specialized sub-agent that can be spawned by the orchestrator."""

    name: str
    role: str
    system_prompt: str
    max_steps: int = 10

    @classmethod
    def from_role(cls, role: str, max_steps: int = 10) -> SubAgent:
        role_config = AGENT_ROLES.get(role, {
            "description": f"General-purpose agent for: {role}",
            "system_prompt": f"You are a {role} agent. Complete the assigned task thoroughly.",
        })
        return cls(
            name=role,
            role=role,
            system_prompt=role_config["system_prompt"],
            max_steps=max_steps,
        )


@dataclass
class SubAgentOrchestrator:
    """Manages and orchestrates multiple sub-agents."""

    active_agents: dict[str, SubAgent] = field(default_factory=dict)
    results: list[SubAgentResult] = field(default_factory=list)

    def spawn_agent(self, role: str, max_steps: int = 10) -> SubAgent:
        agent = SubAgent.from_role(role, max_steps)
        self.active_agents[role] = agent
        logger.info(f"Spawned sub-agent: {role}")
        return agent

    def get_agent(self, role: str) -> SubAgent | None:
        return self.active_agents.get(role)

    def record_result(self, result: SubAgentResult) -> None:
        self.results.append(result)
        if result.agent_name in self.active_agents:
            del self.active_agents[result.agent_name]

    def get_available_roles(self) -> dict[str, str]:
        return {role: config["description"] for role, config in AGENT_ROLES.items()}

    def get_status(self) -> str:
        lines = []
        if self.active_agents:
            lines.append("Active sub-agents:")
            for name, agent in self.active_agents.items():
                lines.append(f"  - {name} (role: {agent.role})")
        if self.results:
            lines.append(f"Completed tasks: {len(self.results)}")
            for r in self.results[-3:]:
                status = "OK" if r.success else "FAILED"
                lines.append(f"  - [{status}] {r.agent_name}: {r.task[:80]}")
        return "\n".join(lines) or "No sub-agents active or completed."
