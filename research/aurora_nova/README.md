# AURORA-NOVA: Event-Driven Rewrite Field (prototype)

## Core proposal

Represent an input as mutable state slots. At each event:

1. A learned residual probe scores every pair of slots for unresolved interaction.
2. A differentiable allocation distributes computation across the highest-scoring pairs.
3. One shared learned rewrite operator transforms each pair.
4. The pair updates are accumulated into the slots.
5. The process repeats for a configurable event budget.

The computation is a sequence of state-rewrite events, not a fixed stack of Transformer blocks, query-key attention layers, or GRUs. Pair allocation is soft and differentiable in this first prototype; it is not a hard discrete event scheduler.

## What is actually different in this prototype?

The computational unit is a **pair-rewrite event**: a shared local operator repeatedly transforms a mutable field of token states, while a learned residual probe allocates each event to relationships it scores as unresolved. This is a concrete architecture experiment, not just a wrapper around a pretrained model.

## Prior-art and novelty caveat

Related families already exist: graph neural networks, iterative refinement, adaptive computation, dynamic routing, and event-driven systems. This prototype does not establish scientific novelty. A defensible novelty claim would require a systematic literature review and experiments showing a distinct mechanism or measurable advantage over close baselines.

## Prototype status

Untrained research prototype. It demonstrates a runnable architecture and gradient flow, not language competence. The tiny model is configured for masked-token prediction; it is not an autoregressive causal language model. No tokenizer, corpus, training recipe, or benchmark claim is included yet.

## Run tests

```bash
python -m unittest research.aurora_nova.test_event_field -v
```

## Required experiments

Compare with parameter-matched MLP, recurrent, Transformer, and graph-message-passing baselines on identical synthetic sequence tasks. Report loss/accuracy, scaling with sequence length, wall time, peak memory, event budget, and ablations of the pair scorer and rewrite operator. Test generalisation to longer sequences and unseen compositional patterns.
