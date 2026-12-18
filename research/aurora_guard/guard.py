"""Experimental pre-commit guard for incremental parameter updates.

The caller supplies a candidate delta and a deterministic evaluator that
returns one scalar loss per protected capability. This module never mutates
the current parameter tensors.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

import torch
from torch import Tensor


LossEvaluator = Callable[[Mapping[str, Tensor]], Mapping[str, float]]


@dataclass(frozen=True)
class GuardResult:
    accepted: bool
    scale: float
    parameters: dict[str, Tensor]
    baseline_losses: dict[str, float]
    candidate_losses: dict[str, float]
    attempts: int
    reason: str


def _validate_inputs(current, delta, tolerances):
    if not current:
        raise ValueError("current parameters cannot be empty")
    if set(current) != set(delta):
        raise ValueError("current and delta must have identical parameter keys")
    if not tolerances:
        raise ValueError("at least one protected capability tolerance is required")
    for name, value in current.items():
        if not isinstance(value, Tensor) or not isinstance(delta[name], Tensor):
            raise TypeError(f"parameter {name!r} and its delta must be tensors")
        if value.shape != delta[name].shape:
            raise ValueError(f"shape mismatch for parameter {name!r}")
    if any(float(value) < 0 for value in tolerances.values()):
        raise ValueError("all tolerances must be non-negative")


def select_safe_update(
    current: Mapping[str, Tensor],
    delta: Mapping[str, Tensor],
    evaluate: LossEvaluator,
    tolerances: Mapping[str, float],
    *,
    max_backtracks: int = 12,
    shrink_factor: float = 0.5,
) -> GuardResult:
    """Choose the largest tested update scale that protects all probe losses.

    evaluate must return a mapping containing every key in tolerances.
    Lower loss is better. An update is accepted only if each protected loss
    stays within its own absolute tolerance of its baseline loss.
    """
    _validate_inputs(current, delta, tolerances)
    if max_backtracks < 0:
        raise ValueError("max_backtracks must be non-negative")
    if not 0.0 < shrink_factor < 1.0:
        raise ValueError("shrink_factor must be between 0 and 1")

    baseline = {k: float(v) for k, v in evaluate(current).items()}
    missing = set(tolerances) - set(baseline)
    if missing:
        raise ValueError(f"evaluator omitted protected capabilities: {sorted(missing)}")

    measured = baseline
    for attempt in range(max_backtracks + 1):
        scale = shrink_factor ** attempt
        candidate = {name: current[name] + scale * delta[name] for name in current}
        measured = {k: float(v) for k, v in evaluate(candidate).items()}
        missing = set(tolerances) - set(measured)
        if missing:
            raise ValueError(f"evaluator omitted protected capabilities: {sorted(missing)}")

        safe = all(measured[key] <= baseline[key] + float(tol)
                   for key, tol in tolerances.items())
        if safe:
            return GuardResult(True, scale, candidate, baseline, measured,
                               attempt + 1,
                               "all protected probe losses stayed within tolerance")

    return GuardResult(False, 0.0,
                       {name: value.clone() for name, value in current.items()},
                       baseline, measured, max_backtracks + 1,
                       "no tested update scale satisfied every protected capability")
