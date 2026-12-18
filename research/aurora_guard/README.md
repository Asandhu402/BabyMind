# AURORA Pre-Commit Capability Guard (research prototype)

## Research question

Can an incremental model update be screened against protected capabilities before it is committed, so that a new skill is acquired only when measured regressions remain within explicit limits?

This is a testable engineering hypothesis, not a claim of a novel algorithm. Related work already includes gradient projection, replay, LoRA-based continual learning, sparse memory fine-tuning, and trust-region methods.

## Initial mechanism

Given current parameters theta, a proposed update delta-theta, protected probe sets P1...Pk, and tolerances epsilon_j:

1. Evaluate baseline loss L_j(theta) on every protected probe.
2. Try scaled candidate updates theta_alpha = theta + alpha * delta-theta, starting at alpha=1.
3. Evaluate every protected loss before committing.
4. Accept the largest tested alpha for which every protected loss remains within its tolerance.
5. Reject the update if no candidate passes.

This first version uses exact probe evaluation and backtracking. It does not yet predict damage from gradients. The next experiment is to compare a gradient-based predicted-damage screen with exact candidate validation, then measure added compute cost.

## Why this is not yet a claimed invention

The general ingredients are established: constrained updates, gradient projection, line search, replay, and continual-learning evaluation. The research question is whether a practical pre-commit guard gives a better acquisition/retention/compute trade-off for small language models than those baselines. A literature review and controlled experiments are required before making any novelty claim.

## Required comparisons

- Naive sequential fine-tuning.
- Replay / experience replay.
- LoRA sequential adaptation.
- A gradient-projection baseline (e.g. GEM-style).
- This guard with identical data, model, update budget, and protected probes.

Report new-task accuracy/loss, each old-task metric, average forgetting, accepted step size, rejected-update rate, wall-clock time, and memory use. Also test whether protected probes are representative; a guard can overfit a tiny probe set.

## Safety and scope

This module only selects candidate parameter tensors supplied by a caller. It does not download data, execute tools, alter a deployed model, or autonomously rewrite code. Production checkpoints should be copied and versioned separately.

## Literature starting points

- https://proceedings.mlr.press/v267/hu25z.html
- https://proceedings.neurips.cc/paper_files/paper/2024/file/b0bc711f48724237b38823c4d9cee10b-Paper-Conference.pdf
- https://arxiv.org/abs/2510.15103
- https://aclanthology.org/2025.babylm-main.20/
