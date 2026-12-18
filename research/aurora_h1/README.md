# AURORA-H1: Qwen-backed hybrid neural prototype

Status: research prototype scaffold. This is not a trained or benchmark-validated model.

## Design

AURORA-H1 keeps a pretrained causal language model as its replaceable language backbone and adds a trainable recurrent pathway at the embedding interface:

1. Token embeddings enter both the pretrained backbone path and a GRU recurrent path.
2. A learned per-token router computes how much recurrent information to mix into each token representation.
3. A normalized residual fusion feeds the resulting embeddings to the original causal LM.
4. The base model is frozen by default; only the recurrent pathway, router and normalization are trained initially.
5. The backbone is loaded through Hugging Face `AutoModelForCausalLM`, so a compatible replacement causal LM can be selected by changing the model ID.

This is a genuine hybrid neural computation experiment (Transformer backbone + recurrent GRU pathway + learned adaptive fusion), not merely external memory software. It does not prove that the hybrid is better. The adapter can hurt quality until trained and evaluated.

## Important compatibility note

Qwen3.5 model repositories and Transformers support can vary by release. Use a model ID that is compatible with the installed Transformers version and exposes a causal-LM interface with input embeddings and `inputs_embeds` support. Do not assume every multimodal checkpoint is compatible.

## Quick start

Use Python 3.11+ and a recent PyTorch/Transformers installation:

```bash
pip install -r requirements.txt

Qwen3.5 support may require the current Transformers development version. Follow the model card's current installation guidance if the released package does not recognize the `qwen3_5` architecture.
```

Set the model ID to the exact Qwen3.5-0.8B checkpoint you have access to:

```bash
python train_adapter.py --model-id huihui-ai/Huihui-Qwen3.5-0.8B-abliterated --train-file data/train.jsonl --output-dir outputs/aurora-h1
```

Each JSONL line must contain a `text` field. This first trainer uses next-token language modelling on your own legally usable text. It does not download training data. The model's tokenizer and weights are fetched from Hugging Face when you run it.

For a first smoke test:

```bash
python smoke_test.py --model-id huihui-ai/Huihui-Qwen3.5-0.8B-abliterated
```

## Current limits

- The selected checkpoint is `huihui-ai/Huihui-Qwen3.5-0.8B-abliterated`, a community abliteration of Qwen3.5-0.8B. Its model card describes it as a crude proof-of-concept; it is not the official Qwen checkpoint.
- Qwen3.5 already uses a hybrid language architecture combining Gated DeltaNet blocks and gated attention blocks. AURORA-H1's GRU branch is an additional research experiment, not the first hybridization of Qwen.
- The first version trains the added GRU/router adapter, not the full Qwen weights.
- The GRU is recomputed over the current prompt during generation; this initial greedy generation path intentionally avoids KV-cache complexity and is slow.
- No long-term memory, tool use, world model, autonomous self-modification, or consciousness claim is implemented in this neural-core prototype.
- A model replacement is not guaranteed to be plug-and-play: tokenizer, hidden size, context length, input-embedding semantics and license must be checked. The adapter's hidden-size-specific weights must be reinitialized or migrated if dimensions differ.
- A fair comparison must use the same prompts, decoding settings, hardware and evaluation set for baseline Qwen vs AURORA-H1.

## First success criteria

1. The wrapper loads the selected checkpoint.
2. A forward pass returns finite logits and loss.
3. Adapter-only training reduces held-out next-token loss without degrading a fixed task suite.
4. On a held-out task set, AURORA-H1 improves at least one target metric while not causing unacceptable regressions elsewhere.

Until these are measured, describe AURORA-H1 as an experimental architecture, not an improvement over Qwen.
