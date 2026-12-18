"""Load a selected causal LM and verify AURORA-H1 forward/backward paths."""
import argparse
import torch
from transformers import AutoTokenizer
from aurora_h1 import AuroraH1ForCausalLM


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--trust-remote-code", action="store_true")
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    args = parser.parse_args()

    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable")
    device = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
    tokenizer = AutoTokenizer.from_pretrained(
        args.model_id, trust_remote_code=args.trust_remote_code
    )
    model = AuroraH1ForCausalLM.from_pretrained(
        args.model_id, torch_dtype=torch.float16 if device == "cuda" else torch.float32,
        trust_remote_code=args.trust_remote_code,
    ).to(device=device, dtype=dtype)
    encoded = tokenizer("AURORA-H1 prototype test.", return_tensors="pt")
    encoded = {k: v.to(device) for k, v in encoded.items()}
    labels = encoded["input_ids"].clone()
    model.train()
    output = model(**encoded, labels=labels)
    if output.logits.shape[:2] != encoded["input_ids"].shape:
        raise AssertionError(f"Unexpected logits shape: {output.logits.shape}")
    if not torch.isfinite(output.loss):
        raise AssertionError("Loss is not finite")
    output.loss.backward()
    trainable = [p for p in model.parameters() if p.requires_grad]
    if not trainable or not any(p.grad is not None for p in trainable):
        raise AssertionError("No adapter gradients were produced")
    print("PASS: load, forward, finite loss, adapter backward")
    print(f"parameters_trainable={sum(p.numel() for p in trainable):,}")
    print(f"loss={float(output.loss.detach()):.5f}")


if __name__ == "__main__":
    main()
