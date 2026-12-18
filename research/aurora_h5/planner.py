"""Generic simulator-backed rollout planner.

The planner only compares outcomes returned by a caller-supplied simulator. It
cannot infer real-world consequences without a valid environment model.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Generic, Iterable, TypeVar

State = TypeVar("State")
Action = TypeVar("Action")


@dataclass(frozen=True)
class PlanResult(Generic[Action]):
    actions: tuple[Action, ...]
    predicted_score: float
    evaluated_sequences: int


def plan(
    initial_state: State,
    action_sequences: Iterable[Iterable[Action]],
    simulate: Callable[[State, tuple[Action, ...]], tuple[State, float]],
) -> PlanResult[Action]:
    """Choose the sequence with the highest simulator-returned score."""
    best_actions: tuple[Action, ...] | None = None
    best_score = float("-inf")
    count = 0
    for sequence in action_sequences:
        actions = tuple(sequence)
        if not actions:
            continue
        _, score = simulate(initial_state, actions)
        if not isinstance(score, (int, float)) or isinstance(score, bool):
            raise TypeError("Simulator score must be numeric")
        if score != score or score in (float("inf"), float("-inf")):
            raise ValueError("Simulator score must be finite")
        count += 1
        if score > best_score:
            best_actions, best_score = actions, float(score)
    if best_actions is None:
        raise ValueError("No non-empty action sequences were evaluated")
    return PlanResult(best_actions, best_score, count)
