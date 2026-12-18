"""Run a reproducible apocalypse episode for each configured model."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .llm_agent import agent_from_config
from .simulator import run_episode


def compare(configs: list[dict[str, Any]], *, max_turns: int = 18) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    for config in configs:
        name = str(config.get("name", "unnamed"))
        try:
            agent = agent_from_config(config)
            episode = run_episode(agent, max_turns=max_turns)
            results.append({
                "name": name,
                "status": "completed",
                "score": episode["score"],
                "history": [
                    {
                        "tool": item["action"].tool,
                        "args": item["action"].args,
                        "rationale": item["action"].rationale,
                        "ok": item["outcome"]["ok"],
                        "message": item["outcome"]["message"],
                    }
                    for item in episode["history"]
                ],
            })
        except Exception as exc:
            results.append({
                "name": name,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
            })
    return {
        "benchmark": "BabyMind fictional apocalypse autonomy benchmark",
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="JSON file containing a list of model configs")
    parser.add_argument("--max-turns", type=int, default=18)
    parser.add_argument("--output", type=Path, default=Path("apocalypse-results.json"))
    args = parser.parse_args()

    configs = json.loads(args.config.read_text(encoding="utf-8"))
    if not isinstance(configs, list) or not configs:
        parser.error("config must contain a non-empty JSON array of model objects")
    result = compare(configs, max_turns=args.max_turns)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for item in result["results"]:
        if item["status"] == "completed":
            score = item["score"]
            print(f'{item["name"]}: score={score["score"]}, rescued={score["rescued"]}, '
                  f'turns={score["turns_used"]}')
        else:
            print(f'{item["name"]}: ERROR {item["error"]}')
    print(f"Full results: {args.output}")
    return 0 if all(item["status"] == "completed" for item in result["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
