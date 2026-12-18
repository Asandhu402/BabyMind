"""Integrated AURORA-H5 inference runtime.

Connects the H1 neural wrapper, H5 routing, local episodic memory and optional
simulator-backed planning. It intentionally does not execute external tools.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Any

import torch

try:
    from .memory import EpisodicMemory
    from .reasoning_router import Route, RoutingDecision, route_task
    from .planner import PlanResult, plan as rollout_plan
except ImportError:  # direct script / research folder on PYTHONPATH
    from memory import EpisodicMemory
    from reasoning_router import Route, RoutingDecision, route_task
    from planner import PlanResult, plan as rollout_plan


@dataclass
class RuntimeResponse:
    text: str
    route: RoutingDecision
    retrieved_memories: list[dict]
    tool_permission_required: bool = False
    plan_result: PlanResult | None = None


class AuroraH5Runtime:
    def __init__(self, model, tokenizer, memory: EpisodicMemory, *, device: str = "cpu"):
        self.model = model
        self.tokenizer = tokenizer
        self.memory = memory
        self.device = torch.device(device)
        self.model.eval()

    @classmethod
    def from_pretrained(
        cls,
        model_id: str = "huihui-ai/Huihui-Qwen3.5-0.8B-abliterated",
        *,
        memory_path: str | Path = "~/.babymind/aurora_h5/memory.jsonl",
        device: str | None = None,
        hybrid: bool = False,
        adapter_path: str | Path | None = None,
    ) -> "AuroraH5Runtime":
        """Load the selected checkpoint. Requires a Transformers build supporting Qwen3.5."""
        from transformers import AutoTokenizer

        selected_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        dtype = (
            torch.bfloat16
            if selected_device.startswith("cuda") and torch.cuda.is_bf16_supported()
            else torch.float32
        )
        tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=False)
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token = tokenizer.eos_token

        if hybrid:
            if adapter_path is None:
                raise ValueError("Hybrid mode requires a trained --adapter checkpoint; use baseline mode until one exists.")
            try:
                from ..aurora_h1.aurora_h1 import AuroraH1ForCausalLM
            except ImportError:
                from aurora_h1 import AuroraH1ForCausalLM
            model = AuroraH1ForCausalLM.from_pretrained(
                model_id, torch_dtype=dtype, low_cpu_mem_usage=True
            )
            model.load_adapter(str(Path(adapter_path).expanduser()), map_location="cpu")
        else:
            from transformers import AutoModelForCausalLM
            model = AutoModelForCausalLM.from_pretrained(
                model_id, torch_dtype=dtype, low_cpu_mem_usage=True
            )
        model.to(selected_device)
        model.eval()
        return cls(
            model, tokenizer,
            EpisodicMemory(Path(memory_path).expanduser()),
            device=selected_device,
        )

    def remember(self, content: str, *, source: str = "explicit-user-memory", tags=()) -> dict:
        """Store a memory only when the caller explicitly invokes this method."""
        return self.memory.add(content, source=source, tags=tags)

    def _format_prompt(self, task: str, memories: list[dict]) -> str:
        system = (
            "You are the language core of AURORA-H5, a local experimental assistant. "
            "Use supplied memory as fallible contextual evidence, not unquestionable truth. "
            "If evidence is missing, say so. Do not claim to have performed actions or simulations "
            "that were not actually performed. Give the answer, not private reasoning traces."
        )
        messages = [{"role": "system", "content": system}]
        if memories:
            memory_text = "\n".join(
                f"- [{item['source']}] {item['content']}" for item in memories
            )
            messages.append({
                "role": "system",
                "content": "Relevant retrieved memories (verify against the current request):\n" + memory_text,
            })
        messages.append({"role": "user", "content": task})
        if hasattr(self.tokenizer, "apply_chat_template"):
            return self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        return "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages) + "\nASSISTANT:"

    @torch.inference_mode()
    def respond(
        self,
        task: str,
        *,
        max_new_tokens: int = 160,
        has_action_request: bool = False,
    ) -> RuntimeResponse:
        if not task.strip():
            raise ValueError("Task cannot be empty")
        decision = route_task(
            task,
            has_action_request=has_action_request,
            memory_available=True,
        )
        memories = self.memory.retrieve(task, limit=5) if decision.retrieve_memory else []
        prompt = self._format_prompt(task, memories)
        encoded = self.tokenizer(prompt, return_tensors="pt")
        encoded = {key: value.to(self.device) for key, value in encoded.items()}
        budget = min(max_new_tokens, max(32, 48 * decision.reasoning_budget))

        if hasattr(self.model, "fusion") and hasattr(self.model, "backbone"):
            output_ids = self.model.generate(
                input_ids=encoded["input_ids"],
                attention_mask=encoded.get("attention_mask"),
                max_new_tokens=budget,
                eos_token_id=self.tokenizer.eos_token_id,
            )
        else:
            output_ids = self.model.generate(
                **encoded,
                max_new_tokens=budget,
                do_sample=False,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id,
            )
        prompt_length = encoded["input_ids"].shape[1]
        answer = self.tokenizer.decode(
            output_ids[0, prompt_length:], skip_special_tokens=True
        ).strip()
        return RuntimeResponse(
            text=answer,
            route=decision,
            retrieved_memories=memories,
            tool_permission_required=decision.require_tool_permission,
        )

    def simulate_plan(self, initial_state: Any, action_sequences, simulator: Callable):
        """Plan only against an explicitly supplied simulator."""
        return rollout_plan(initial_state, action_sequences, simulator)
