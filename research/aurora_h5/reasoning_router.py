"""Small, inspectable adaptive task router for AURORA-H5.

This first policy is deterministic and intentionally conservative. It routes work;
it does not itself reason or claim to measure intelligence.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Route(str, Enum):
    DIRECT = "direct"
    RETRIEVE = "retrieve_then_answer"
    REASON = "multi_step_reasoning"
    PLAN = "simulate_and_plan"
    TOOL = "permissioned_tool"


@dataclass(frozen=True)
class RoutingDecision:
    route: Route
    reasoning_budget: int
    retrieve_memory: bool
    require_simulator: bool
    require_tool_permission: bool
    explanation: str


def route_task(
    task: str,
    *,
    has_action_request: bool = False,
    has_simulator: bool = False,
    memory_available: bool = True,
) -> RoutingDecision:
    """Choose a bounded processing path from explicit task cues."""
    text = task.lower()
    if has_action_request:
        return RoutingDecision(
            Route.TOOL, 2, memory_available, False, True,
            "An external action was requested; permission checks are mandatory.",
        )
    planning_cues = ("plan", "what happens if", "compare outcomes", "strategy", "simulate")
    if any(cue in text for cue in planning_cues):
        return RoutingDecision(
            Route.PLAN if has_simulator else Route.REASON,
            4, memory_available, has_simulator, False,
            "The task asks for planning; use a simulator if one is supplied, otherwise reason without claiming simulation.",
        )
    reasoning_cues = ("why", "prove", "derive", "debug", "analyze", "step by step")
    if any(cue in text for cue in reasoning_cues):
        return RoutingDecision(
            Route.REASON, 3, memory_available, False, False,
            "The task contains multi-step reasoning cues.",
        )
    if memory_available and any(cue in text for cue in ("remember", "previous", "last time", "my project")):
        return RoutingDecision(
            Route.RETRIEVE, 2, True, False, False,
            "The task references prior context; retrieve relevant records first.",
        )
    return RoutingDecision(
        Route.DIRECT, 1, False, False, False,
        "No additional processing path was indicated.",
    )
