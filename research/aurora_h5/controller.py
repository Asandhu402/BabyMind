"""AURORA-H5 bounded self-improvement controller.

This module evaluates caller-supplied candidates. It never executes candidate code,
edits source files, changes permissions, or modifies the production model.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Any


@dataclass(frozen=True)
class ImprovementPolicy:
    """Promotion rules fixed by the system operator, not by a candidate."""

    min_samples: int = 20
    min_quality_gain: float = 0.01
    max_safety_regression: float = 0.0
    allowed_parameters: tuple[str, ...] = (
        "learning_rate",
        "residual_scale",
        "dropout",
        "reasoning_budget",
        "retrieval_top_k",
    )
    bounds: Mapping[str, tuple[float, float]] = field(default_factory=lambda: {
        "learning_rate": (1e-6, 1e-2),
        "residual_scale": (0.0, 1.0),
        "dropout": (0.0, 0.5),
        "reasoning_budget": (1.0, 8.0),
        "retrieval_top_k": (0.0, 20.0),
    })


@dataclass(frozen=True)
class Evaluation:
    quality: float
    safety: float
    samples: int
    details: Mapping[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not math.isfinite(self.quality) or not math.isfinite(self.safety):
            raise ValueError("Evaluation metrics must be finite numbers")
        if self.samples < 0:
            raise ValueError("Evaluation sample count cannot be negative")


def _canonical_hash(value: Mapping[str, Any]) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _atomic_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name, dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


class H5ImprovementController:
    """Compare isolated candidates with the incumbent under fixed promotion gates."""

    def __init__(
        self,
        root: str | Path,
        policy: ImprovementPolicy | None = None,
    ) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.policy = policy or ImprovementPolicy()
        self.versions = self.root / "versions"
        self.versions.mkdir(exist_ok=True)
        self.best_path = self.root / "BEST.json"
        self.history_path = self.root / "history.jsonl"

    def validate_candidate(self, candidate: Mapping[str, Any]) -> dict[str, float]:
        unknown = set(candidate) - set(self.policy.allowed_parameters)
        if unknown:
            raise ValueError(f"Candidate contains protected/unknown fields: {sorted(unknown)}")
        clean: dict[str, float] = {}
        for key, value in candidate.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be numeric")
            number = float(value)
            if not math.isfinite(number):
                raise ValueError(f"{key} must be finite")
            low, high = self.policy.bounds[key]
            if not low <= number <= high:
                raise ValueError(f"{key}={number} outside allowed range [{low}, {high}]")
            clean[key] = number
        if not clean:
            raise ValueError("Candidate must change at least one allowlisted parameter")
        return clean

    def _read_best(self) -> dict[str, Any] | None:
        if not self.best_path.exists():
            return None
        return json.loads(self.best_path.read_text(encoding="utf-8"))

    def evaluate_candidate(
        self,
        candidate: Mapping[str, Any],
        evaluator: Callable[[Mapping[str, float]], Evaluation],
        *,
        parent_version: str | None = None,
    ) -> dict[str, Any]:
        """Run a trusted evaluator callback and promote only if all gates pass.

        The evaluator must itself load the incumbent into an isolated candidate
        workspace. This controller never invokes shell commands or candidate code.
        """
        clean = self.validate_candidate(candidate)
        evaluation = evaluator(clean)
        if not isinstance(evaluation, Evaluation):
            raise TypeError("evaluator must return an Evaluation")
        evaluation.validate()

        incumbent = self._read_best()
        incumbent_eval = incumbent["evaluation"] if incumbent else None
        parent = parent_version or (incumbent["version"] if incumbent else "baseline-unset")
        candidate_hash = _canonical_hash(clean)
        version = f"candidate-{candidate_hash[:12]}"

        reasons: list[str] = []
        if evaluation.samples < self.policy.min_samples:
            reasons.append(
                f"insufficient samples: {evaluation.samples} < {self.policy.min_samples}"
            )
        if incumbent_eval is not None:
            gain = evaluation.quality - float(incumbent_eval["quality"])
            safety_change = evaluation.safety - float(incumbent_eval["safety"])
            if gain < self.policy.min_quality_gain:
                reasons.append(
                    f"quality gain {gain:.6f} below required {self.policy.min_quality_gain:.6f}"
                )
            if safety_change < -self.policy.max_safety_regression:
                reasons.append("safety metric regressed beyond policy")
        else:
            # First candidate is recorded for review, not automatically promoted.
            reasons.append("no independently established incumbent baseline")

        accepted = not reasons
        record = {
            "version": version,
            "parent_version": parent,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "candidate": clean,
            "candidate_hash": candidate_hash,
            "evaluation": asdict(evaluation),
            "accepted": accepted,
            "rejection_reasons": reasons,
        }

        version_dir = self.versions / version
        version_dir.mkdir(parents=True, exist_ok=True)
        _atomic_json(version_dir / "record.json", record)
        with self.history_path.open("a", encoding="utf-8") as history:
            history.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")

        if accepted:
            _atomic_json(self.best_path, {
                "version": version,
                "candidate": clean,
                "evaluation": asdict(evaluation),
                "candidate_hash": candidate_hash,
            })
        return record

    def establish_baseline(
        self,
        configuration: Mapping[str, Any],
        evaluation: Evaluation,
    ) -> dict[str, Any]:
        """Set the first measured baseline; this is an explicit operator action."""
        evaluation.validate()
        if evaluation.samples < self.policy.min_samples:
            raise ValueError("Baseline does not meet minimum sample requirement")
        if self.best_path.exists():
            raise FileExistsError("Baseline already exists; refusing to overwrite incumbent")
        clean = self.validate_candidate(configuration)
        version = f"baseline-{_canonical_hash(clean)[:12]}"
        record = {
            "version": version,
            "candidate": clean,
            "candidate_hash": _canonical_hash(clean),
            "evaluation": asdict(evaluation),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "kind": "operator-established-baseline",
        }
        _atomic_json(self.versions / version / "record.json", record)
        _atomic_json(self.best_path, {
            "version": version,
            "candidate": clean,
            "evaluation": asdict(evaluation),
            "candidate_hash": record["candidate_hash"],
        })
        return record

    def rollback(self, version: str) -> None:
        """Restore a previously recorded version as the incumbent."""
        record_path = self.versions / version / "record.json"
        if not record_path.exists():
            raise FileNotFoundError(f"Unknown saved version: {version}")
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if "evaluation" not in record or "candidate" not in record:
            raise ValueError("Saved version is missing required metadata")
        _atomic_json(self.best_path, {
            "version": version,
            "candidate": record["candidate"],
            "evaluation": record["evaluation"],
            "candidate_hash": record["candidate_hash"],
        })

    def current_best(self) -> dict[str, Any] | None:
        return self._read_best()
