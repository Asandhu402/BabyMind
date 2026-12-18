# AURORA-NOVA: Event-Driven Rewrite Field (prototype)

This is a from-scratch experimental computation cell. It is not a pretrained-model adapter and does not use Transformer attention, GRUs, or a fixed stack of neural layers.

## Core proposal

Represent a sequence as a set of mutable state slots. At each computation event:

1. Score all slot pairs using their current content and unresolved prediction residual.
2. Select one pair (or a small batch of disjoint pairs).
3. Apply one shared learned rewrite operator to the pair.
4. Write the changed states back and update their residual signals.
5. Stop at a fixed event budget or when the unresolved signal falls below a threshold.

The computation graph is therefore created dynamically for each input. The same operator is reused at every event; there is no predetermined layer-by-layer route.

## Why investigate this?

It changes the basic unit of computation from a fixed layer to an event: a local interaction selected because the current state indicates unresolved information. The hypothesis is that sparse, input-specific interaction schedules may give a useful accuracy/compute trade-off on small algorithmic and language tasks.

This is a research hypothesis, not an established novel discovery. Dynamic routing, graph neural networks, iterative refinement, and event-driven systems all have prior art. A literature review is required before making a novelty claim.

## Prototype status

This is an untrained research prototype. It demonstrates a runnable architecture and gradient flow, not language competence. It has no tokenizer, corpus, training recipe, or benchmark claim yet.

## Run

```bash
python -m unittest research.aurora_nova.test_event_field -v
```

## Next experiments

- Compare against a parameter-matched MLP, recurrent network, and Transformer on the same synthetic sequence tasks.
- Measure accuracy versus number of rewrite events, wall time, and peak memory.
- Ablate pair selection, residual signal, shared operator, and stopping criterion.
- Test whether learned event schedules generalize to longer sequences than seen during training.
