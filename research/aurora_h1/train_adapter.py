"""Minimal adapter-only trainer for AURORA-H1 JSONL text data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from torch.utils.data import Dataset, DataLoader
from transformers import AutoTokenizer

try:
    from .aurora_h1 import AuroraH1ForCausalLM
except ImportError:
    from aurora_h1 import AuroraH1ForCausalLM


class JsonlTextDataset(Dataset):
    def __init__(self, path: str, tokenizer, max_length: int):
        self.rows = []
        with open(path, "r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                item = json.loads(line)
                text = item.get("text")
                if not isinstance(text, str) or not text.strip():
                    raise ValueError(f"Line {line_number}: expected non-empty 'text'")
                encoded = tokenizer(
                    text, truncation=True, max_length=max_length,
                    add_special_tokens=True,
                )["input_ids"]
                if len(encoded) >= 2:
                    self.rows.append(encoded)
        if not self.rows:
            raise ValueError("No usable training sequences (need at least 2 tokens each)")

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        return self.rows[index]


def collate(batch, pad_id: int):
    length = max(map(len, batch))
    ids = torch.full((len(batch), length), pad_id, dtype=torch.long)
    mask = torch.zeros((len(batch), length), dtype=torch.long)
    labels = torch.full((len(batch), length), -100, dtype=torch.long)
    for i, row in enumerate(batch):
        ids[i, :len(row)] = torch.tensor(row, dtype=torch.long)
        mask[i, :len(row)] = 1
        labels[i, :len(row)] = torch.tensor(row, dtype=torch.long)
    return ids, mask, labels


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--train-file", required=True)
    parser.add_argument("--output-dir", default="outputs/aurora-h1")
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--trust-remote-code", action="store_true")
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    args = parser.parse_args()

    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable")
    device = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
    dtype = (torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported()
             else torch.float32)

    tokenizer = AutoTokenizer.from_pretrained(
        args.model_id, trust_remote_code=args.trust_remote_code
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AuroraH1ForCausalLM.from_pretrained(
        args.model_id, torch_dtype=dtype,
        trust_remote_code=args.trust_remote_code,
    ).to(device=device, dtype=dtype)
    dataset = JsonlTextDataset(args.train_file, tokenizer, args.max_length)
    loader = DataLoader(
        dataset, batch_size=args.batch_size, shuffle=True,
        collate_fn=lambda rows: collate(rows, tokenizer.pad_token_id),
    )
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=args.lr
    )
    model.train()
    for epoch in range(args.epochs):
        total = 0.0
        steps = 0
        for input_ids, attention_mask, labels in loader:
            input_ids = input_ids.to(device)
            attention_mask = attention_mask.to(device)
            labels = labels.to(device)
            optimizer.zero_grad(set_to_none=True)
            output = model(
                input_ids=input_ids,
                attention_mask=attention_mask,
                labels=labels,
            )
            if output.loss is None or not torch.isfinite(output.loss):
                raise RuntimeError("Non-finite or missing training loss")
            output.loss.backward()
            torch.nn.utils.clip_grad_norm_(
                [p for p in model.parameters() if p.requires_grad], 1.0
            )
            optimizer.step()
            total += float(output.loss.detach())
            steps += 1
        print(f"epoch={epoch + 1} mean_loss={total / max(steps, 1):.5f}")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    model.save_adapter(str(output_dir / "aurora_h1_adapter.pt"))
    tokenizer.save_pretrained(output_dir / "tokenizer")
    print(f"Saved adapter to {output_dir / 'aurora_h1_adapter.pt'}")


if __name__ == "__main__":
    main()
