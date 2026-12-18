"""Compare baseline Qwen and AURORA-H1 on the same JSONL text set.

Input format: one JSON object per line, with a non-empty "text" field.
This reports causal-LM validation loss/perplexity; it is not a complete reasoning
or safety benchmark.
"""
from __future__ import annotations

import argparse
import gc
import json
import math
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

try:
    from .aurora_h1 import AuroraH1ForCausalLM
except ImportError:
    from aurora_h1 import AuroraH1ForCausalLM


def load_texts(path: Path, limit: int) -> list[str]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                rows.append(text.strip())
            if len(rows) >= limit:
                break
    if not rows:
        raise ValueError("No usable {'text': ...} rows found in evaluation file")
    return rows


@torch.inference_mode()
def evaluate(model, tokenizer, texts: list[str], device: str, max_length: int) -> dict:
    model.eval()
    total_loss = 0.0
    total_tokens = 0
    for text in texts:
        batch = tokenizer(
            text, return_tensors="pt", truncation=True, max_length=max_length
        )
        input_ids = batch["input_ids"].to(device)
        attention_mask = batch["attention_mask"].to(device)
        labels = input_ids.clone()
        labels[attention_mask == 0] = -100
        outputs = model(
            input_ids=input_ids,
            attention_mask=attention_mask,
            labels=labels,
        )
        count = int((labels[:, 1:] != -100).sum().item())
        if count:
            total_loss += float(outputs.loss.item()) * count
            total_tokens += count
    if not total_tokens:
        raise ValueError("Evaluation set produced no prediction tokens")
    mean_loss = total_loss / total_tokens
    return {
        "mean_token_loss": mean_loss,
        "perplexity": math.exp(min(mean_loss, 80.0)),
        "predicted_tokens": total_tokens,
    }


def load_model(model_id: str, hybrid: bool, device: str, dtype, adapter_path: str | None = None):
    if hybrid:
        if adapter_path is None:
            raise ValueError("Pass --adapter with a trained H1 adapter checkpoint")
        model = AuroraH1ForCausalLM.from_pretrained(
            model_id, torch_dtype=dtype, low_cpu_mem_usage=True
        )
        model.load_adapter(adapter_path, map_location="cpu")
    else:
        model = AutoModelForCausalLM.from_pretrained(
            model_id, torch_dtype=dtype, low_cpu_mem_usage=True
        )
    return model.to(device).eval()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="JSONL file containing {'text': ...}")
    parser.add_argument("--model", default="huihui-ai/Huihui-Qwen3.5-0.8B-abliterated")
    parser.add_argument("--adapter", required=True, help="Trained aurora_h1_adapter.pt checkpoint")
    parser.add_argument("--max-samples", type=int, default=100)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--device", default=None)
    parser.add_argument("--output", default="aurora_h1_eval.json")
    args = parser.parse_args()

    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    dtype = (
        torch.bfloat16
        if device.startswith("cuda") and torch.cuda.is_bf16_supported()
        else torch.float32
    )
    data = load_texts(Path(args.data), args.max_samples)
    tokenizer = AutoTokenizer.from_pretrained(args.model, trust_remote_code=False)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    results = {"model": args.model, "samples": len(data), "device": device}
    for label, hybrid in (("baseline", False), ("aurora_h1", True)):
        print(f"Evaluating {label} on {len(data)} examples...")
        model = load_model(args.model, hybrid, device, dtype, args.adapter if hybrid else None)
        results[label] = evaluate(model, tokenizer, data, device, args.max_length)
        del model
        gc.collect()
        if device.startswith("cuda"):
            torch.cuda.empty_cache()

    results["h1_minus_baseline_loss"] = (
        results["aurora_h1"]["mean_token_loss"]
        - results["baseline"]["mean_token_loss"]
    )
    Path(args.output).write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(results, indent=2))
    print(f"Saved: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
