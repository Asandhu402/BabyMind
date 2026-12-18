# AURORA-H5: integrated local AI research prototype

**Status: connected inference scaffold; real checkpoint load, training and benchmark validation still pending.**

AURORA-H5 is a system around a replaceable neural core. Its five layers are:

1. **Hybrid neural core** — Qwen3.5 with the experimental H1 GRU recurrent pathway and adaptive embedding fusion.
2. **Adaptive reasoning** — deterministic first-pass routing for direct answers, memory retrieval, multi-step tasks, planning and permission-gated action requests.
3. **Persistent memory** — explicit local episodic memory with source provenance and lexical retrieval.
4. **World-model interface** — rollout planning against a caller-supplied simulator. No learned world model is claimed yet.
5. **Controlled self-improvement** — bounded configuration experiments, fixed evaluation gates, version records and rollback. It cannot edit production source, permissions, safety rules or the host OS.

## Important model warning

The selected community checkpoint, `huihui-ai/Huihui-Qwen3.5-0.8B-abliterated`, is described by its model card as a proof-of-concept with substantially reduced refusal/safety filtering. H5 therefore does not automatically execute tools or real-world actions. Use local sandboxing and do not expose this model to untrusted tool access.

## Current files

- `runtime.py`: connects the neural model, router and memory for inference.
- `run_local.py`: interactive local shell; `/remember ...` explicitly saves a local memory; `/quit` exits.
- `reasoning_router.py`: transparent task routing and bounded reasoning budgets.
- `memory.py`: JSONL episodic memory with provenance and lexical retrieval (not semantic/vector memory).
- `planner.py`: generic rollout planner requiring a supplied simulator (not a learned world model).
- `controller.py`: isolated candidate evaluation gates and rollback.
- `test_*.py`: CPU-only tests using mock models for the integrated runtime and H5 components.

## Install on Ubuntu

Use Python 3.11 or 3.12 in a virtual environment. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r research/aurora_h1/requirements.txt
```

The Transformers dependency tracks its current GitHub main branch because Qwen3.5 support may not exist in older stable releases. This is a moving dependency; pin a tested commit before making a reproducible release.

## Run the CPU-only scaffold tests

```bash
python -m unittest discover -s research/aurora_h5 -p 'test_*.py' -v
```

These tests use mock model/tokenizer objects. Passing them does **not** prove that the real Qwen checkpoint loads.

## Run AURORA-H5

From the repository root:

```bash
python -m research.aurora_h5.run_local
```

Options include `--device cpu`, `--device cuda`, `--baseline` (original model without H1), `--model MODEL_ID`, and `--memory PATH`.

First run downloads the checkpoint. CPU mode is the safe initial check on a laptop. The H1 generation path currently recomputes the full sequence at every token and will be slow; KV-cache support is future work.

## Train H1 and compare against baseline

Prepare a training JSONL file with one `{"text":"..."}` record per line. Use data you have permission to use. Start with a small dataset and short sequences:

```bash
python -m research.aurora_h1.train_adapter \\
  --model-id huihui-ai/Huihui-Qwen3.5-0.8B-abliterated \\
  --train-file path/to/train.jsonl \\
  --output-dir outputs/aurora-h1 \\
  --max-length 128 --batch-size 1 --epochs 1 --device cpu
```

After training, start the hybrid runtime with the saved adapter:

```bash
python -m research.aurora_h5.run_local --hybrid --adapter outputs/aurora-h1/aurora_h1_adapter.pt
```

Prepare a separate held-out JSONL file with one `{"text":"..."}` record per line. Do not use training examples in evaluation:

```bash
python -m research.aurora_h1.evaluate \\
  --data path/to/held_out.jsonl \\
  --adapter outputs/aurora-h1/aurora_h1_adapter.pt \\
  --max-samples 100
```

The script compares mean next-token loss and perplexity on identical examples. This is a language-model metric, not a complete reasoning, memory or safety benchmark. A fair experiment needs the same tokenizer, data, context length and precision, plus repeated runs.

## What is not yet complete

- The real Qwen3.5 checkpoint has not yet been loaded in this environment.
- H1 adapter training has not yet been run.
- H5 memory retrieval is connected to prompts, but not yet to semantic embeddings.
- The task router is heuristic, not a learned policy.
- Planning requires a real simulator supplied by the application.
- Self-improvement currently evaluates numeric configuration candidates; it does not autonomously redesign neural architecture.
- No performance or capability improvement is claimed until held-out experiments demonstrate it.

**Promotion rule:** no candidate replaces the incumbent without a measured quality gain, adequate sample count, and no prohibited safety regression.
