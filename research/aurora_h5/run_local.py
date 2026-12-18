"""Interactive local AURORA-H5 shell."""
from __future__ import annotations

import argparse
import sys

try:
    from .runtime import AuroraH5Runtime
except ImportError:
    from runtime import AuroraH5Runtime


def main() -> int:
    parser = argparse.ArgumentParser(description="Run AURORA-H5 locally")
    parser.add_argument("--model", default="huihui-ai/Huihui-Qwen3.5-0.8B-abliterated")
    parser.add_argument("--memory", default="~/.babymind/aurora_h5/memory.jsonl")
    parser.add_argument("--device", default=None, help="cpu or cuda; defaults to auto")
    parser.add_argument("--hybrid", action="store_true", help="Enable H1; requires a trained adapter checkpoint")
    parser.add_argument("--adapter", default=None, help="Path to aurora_h1_adapter.pt produced by train_adapter.py")
    parser.add_argument("--max-new-tokens", type=int, default=160)
    args = parser.parse_args()

    print("Loading AURORA-H5 model; first run may download model files...")
    try:
        runtime = AuroraH5Runtime.from_pretrained(
            args.model, memory_path=args.memory, device=args.device,
            hybrid=args.hybrid, adapter_path=args.adapter,
        )
    except Exception as exc:
        print(f"Model load failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("Check the current Transformers Qwen3.5 support, network access, and available RAM.", file=sys.stderr)
        return 2

    print("AURORA-H5 ready. Commands: /remember <text>, /quit")
    while True:
        try:
            task = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not task:
            continue
        if task in {"/quit", "/exit"}:
            break
        if task.startswith("/remember "):
            content = task[len("/remember "):].strip()
            if content:
                record = runtime.remember(content)
                print(f"Saved local memory at {record['created_at']}")
            continue
        try:
            result = runtime.respond(task, max_new_tokens=args.max_new_tokens)
            print(f"\nAURORA [{result.route.route.value}]: {result.text}")
            if result.tool_permission_required:
                print("External action blocked: a separate explicit permissioned tool adapter is required.")
        except Exception as exc:
            print(f"Generation failed: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
