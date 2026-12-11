"""Central registry for the seven specialised PSYNERGY AI agents."""

from __future__ import annotations

import asyncio
import importlib
import inspect
import logging
from dataclasses import dataclass
from typing import Any, Callable

from app.contracts.agent import AGENT_IDS, AgentState
from app.contracts.schemas import AgentExecutionResult
from app.core.config import get_settings

logger = logging.getLogger("psynergy.orchestration.registry")

AgentCallable = Callable[[AgentState], Any]


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    module_path: str
    callable_name: str
    owner: str


CANONICAL_AGENT_SPECS: dict[str, AgentSpec] = {
    "emotional_support": AgentSpec(
        agent_id="emotional_support",
        module_path="app.ai.agents",
        callable_name="emotional_support_agent",
        owner="Atharva",
    ),
    "intervention": AgentSpec(
        agent_id="intervention",
        module_path="app.ai.agents",
        callable_name="intervention_agent",
        owner="Atharva",
    ),
    "voice_interaction": AgentSpec(
        agent_id="voice_interaction",
        module_path="app.ai.agents",
        callable_name="voice_interaction_agent",
        owner="Atharva",
    ),
    "assessment": AgentSpec(
        agent_id="assessment",
        module_path="app.intelligence.agents",
        callable_name="assessment_agent",
        owner="Vedant",
    ),
    "behavioural_analysis": AgentSpec(
        agent_id="behavioural_analysis",
        module_path="app.intelligence.agents",
        callable_name="behavioural_analysis_agent",
        owner="Vedant",
    ),
    "risk_detection": AgentSpec(
        agent_id="risk_detection",
        module_path="app.intelligence.agents",
        callable_name="risk_detection_agent",
        owner="Vedant",
    ),
    "personalisation": AgentSpec(
        agent_id="personalisation",
        module_path="app.intelligence.agents",
        callable_name="personalisation_agent",
        owner="Vedant",
    ),
}


class AgentRegistry:
    """Lazy-loading, timeout-enforcing registry for all seven specialised agents."""

    _MODEL_HEAVY_AGENTS: frozenset[str] = frozenset(
        {"emotional_support", "intervention", "voice_interaction"}
    )

    def __init__(
        self,
        overrides: dict[str, AgentCallable] | None = None,
        timeout_seconds: float | None = None,
        ai_timeout_seconds: float | None = None,
        isolated: bool = False,
    ) -> None:
        self._overrides: dict[str, AgentCallable] = {}
        self._isolated = isolated
        if overrides:
            for agent_id, fn in overrides.items():
                self.register_override(agent_id, fn)
        settings = get_settings()
        self._timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.agent_timeout_seconds
        )
        self._ai_timeout_seconds = (
            ai_timeout_seconds
            if ai_timeout_seconds is not None
            else (
                timeout_seconds
                if timeout_seconds is not None
                else settings.ai_timeout_seconds
            )
        )

    def register_override(self, agent_id: str, fn: AgentCallable) -> None:
        """Register an injected agent callable (primarily for isolated tests)."""
        if agent_id not in AGENT_IDS:
            raise ValueError(f"Unknown agent_id: {agent_id}")
        self._overrides[agent_id] = fn

    def resolve(self, agent_id: str) -> tuple[AgentCallable | None, bool, str | None]:
        """Resolve an agent implementation. Returns (callable, is_override, unavailable_reason)."""
        if agent_id not in CANONICAL_AGENT_SPECS:
            return None, False, f"Unknown agent identifier: {agent_id}"

        if agent_id in self._overrides:
            return self._overrides[agent_id], True, None

        if self._isolated:
            return None, False, f"Agent '{agent_id}' is disabled in isolated registry"

        spec = CANONICAL_AGENT_SPECS[agent_id]
        try:
            module = importlib.import_module(spec.module_path)
        except ModuleNotFoundError as exc:
            if exc.name == spec.module_path or spec.module_path.startswith(f"{exc.name}."):
                return None, False, f"Agent module '{spec.module_path}' is not yet integrated"
            return None, False, f"Missing dependency '{exc.name}' for {spec.module_path}"
        except Exception as exc:
            logger.error("Error importing %s: %s", spec.module_path, type(exc).__name__)
            return None, False, f"Import error in '{spec.module_path}': {type(exc).__name__}"

        fn = getattr(module, spec.callable_name, None)
        if fn is None or not callable(fn):
            return (
                None,
                False,
                f"Callable '{spec.callable_name}' not found in '{spec.module_path}'",
            )
        return fn, False, None

    def get_status(self) -> dict[str, dict[str, Any]]:
        """Report honest availability of all seven canonical agents."""
        status_map: dict[str, dict[str, Any]] = {}
        for agent_id in AGENT_IDS:
            fn, is_override, reason = self.resolve(agent_id)
            status_map[agent_id] = {
                "available": fn is not None,
                "test_double": is_override,
                "reason": reason,
            }
        return status_map

    async def invoke(
        self, agent_id: str, state: AgentState
    ) -> tuple[AgentExecutionResult, dict[str, Any] | None]:
        """Execute a resolved agent with timeout and structured error capture."""
        fn, _is_override, reason = self.resolve(agent_id)
        if fn is None:
            return (
                AgentExecutionResult(
                    agent=agent_id,
                    success=False,
                    available=False,
                    error=reason or "Agent unavailable",
                ),
                None,
            )

        effective_timeout = (
            self._ai_timeout_seconds
            if agent_id in self._MODEL_HEAVY_AGENTS
            else self._timeout_seconds
        )

        try:
            if inspect.iscoroutinefunction(fn):
                coro = fn(state)
            else:
                coro = asyncio.to_thread(fn, state)

            raw_result = await asyncio.wait_for(coro, timeout=effective_timeout)
            if raw_result is None:
                raw_result = {}
            if not isinstance(raw_result, dict):
                return (
                    AgentExecutionResult(
                        agent=agent_id,
                        success=False,
                        available=True,
                        error=f"Agent '{agent_id}' returned invalid state type {type(raw_result).__name__}",
                    ),
                    None,
                )
            return (
                AgentExecutionResult(
                    agent=agent_id,
                    success=True,
                    available=True,
                    output=raw_result,
                ),
                raw_result,
            )
        except TimeoutError:
            logger.warning("Agent '%s' timed out after %.1fs", agent_id, self._timeout_seconds)
            return (
                AgentExecutionResult(
                    agent=agent_id,
                    success=False,
                    available=True,
                    error=f"Agent '{agent_id}' timed out",
                ),
                None,
            )
        except Exception as exc:
            logger.error("Agent '%s' raised %s", agent_id, type(exc).__name__)
            return (
                AgentExecutionResult(
                    agent=agent_id,
                    success=False,
                    available=True,
                    error=f"Agent '{agent_id}' failed ({type(exc).__name__})",
                ),
                None,
            )
