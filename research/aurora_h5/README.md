# AURORA-H5: controlled self-improving AI system

**Status: architecture and safe research scaffold. Not a trained or validated AI.**

AURORA-H5 is the next system-level target built around a replaceable neural core. It combines five cooperating capabilities:

1. **Hybrid neural core** — a pretrained language model plus optional recurrent/adaptive pathways (the current H1 work is the first neural experiment).
2. **Adaptive reasoning** — a conservative task router selects direct answering, retrieval, multi-step reasoning, simulator-backed planning, or permissioned tool use.
3. **Persistent memory** — provenance-tagged episodic records and retrieval, kept outside model weights.
4. **World-model interface** — compare action sequences through an explicit simulator/environment adapter. The included planner is only a generic interface, not a learned world model.
5. **Controlled self-improvement** — propose bounded configuration changes, evaluate them in isolation, promote only measured improvements, and retain rollback snapshots.

## Non-negotiable architecture boundaries

- The production model and current best adapter are immutable during an experiment.
- Candidate experiments run in separate directories and never overwrite the incumbent.
- Only allowlisted hyperparameters/configuration fields can be changed by the experiment controller.
- No automatic edits to source code, permissions, safety rules, credentials, or the host operating system.
- Promotion requires a minimum evaluation sample count, a quality improvement threshold, and no safety-metric regression beyond configured limits.
- Every evaluation records the candidate configuration, metrics, parent version and timestamp.
- A failed candidate is rejected; the previous best remains active.
- Tool execution and real-world actions require a separate permission layer and explicit policies.

## Current implementation

- `reasoning_router.py`: inspectable task routing with bounded reasoning budgets and explicit tool-permission requirements.
- `controller.py`: bounded candidate evaluation, promotion gate, version snapshots and rollback pointer.
- `memory.py`: local JSONL episodic memory with provenance and lexical retrieval. This is a baseline store, not semantic/vector memory.
- `planner.py`: generic rollout planner requiring a caller-supplied simulator. It does not pretend to predict the real world by itself.
- `test_h5.py` and `test_router.py`: tests for promotion/rejection, memory retrieval, planner behavior and routing.

## Run tests

From the repository root:

```bash
python -m unittest discover -s research/aurora_h5 -p 'test_*.py' -v
```

No model weights or network access are needed for these tests.

## How H5 connects to H1

H1 remains the neural-core experiment. H5 is the larger cognitive system around that replaceable core. The controller deliberately does not claim that H1 has improved Qwen: a real baseline-vs-candidate benchmark is still required. A future integration should expose H1's adapter settings and checkpoint identity as allowlisted candidate parameters, then run the same fixed evaluation suite against both baseline and candidate.

## Development order

1. Run the H5 scaffold tests.
2. Load the exact selected Qwen checkpoint and verify real forward/generation compatibility.
3. Establish baseline measurements on a fixed, held-out evaluation set.
4. Train and evaluate H1 without changing the baseline.
5. Connect episodic memory and retrieval to the model through a documented adapter.
6. Connect the router to model inference and add simulator-backed planning.
7. Enable bounded self-improvement only after repeatable evaluation exists.

**Success means measured gains on predeclared tasks without unacceptable regressions.** More modules, longer reasoning, or self-modification alone do not count as improvement.
