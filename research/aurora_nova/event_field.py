"""AURORA-NOVA: event-driven pair-rewrite computation.

A minimal, untrained research prototype. It has no Transformer blocks,
query-key attention, GRU, or fixed stack of neural layers. At each event,
a learned residual scorer allocates interaction mass across state-slot pairs;
one shared rewrite operator updates the slots.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import Tensor, nn


@dataclass
class FieldOutput:
    states: Tensor
    event_scores: Tensor
    events_used: int


class PairRewriteField(nn.Module):
    """Apply a sequence of learned, pair-local rewrite events.

    Input/output shape: [batch, slots, width]. The soft pair allocation keeps
    the routing scorer differentiable, unlike a hard argmax-only selector.
    """

    def __init__(self, width: int, max_events: int = 16, temperature: float = 1.0):
        super().__init__()
        if width < 2:
            raise ValueError("width must be >= 2")
        if max_events < 0:
            raise ValueError("max_events must be >= 0")
        if temperature <= 0:
            raise ValueError("temperature must be > 0")
        self.width = width
        self.max_events = max_events
        self.temperature = temperature
        self.pair_encoder = nn.Sequential(
            nn.Linear(width * 4, width * 2),
            nn.Tanh(),
            nn.Linear(width * 2, width * 2),
        )
        self.write_gate = nn.Linear(width * 2, 2)
        self.residual_probe = nn.Sequential(
            nn.Linear(width * 2, width),
            nn.Tanh(),
            nn.Linear(width, 1),
        )
        self.norm = nn.LayerNorm(width)

    def _pair_features(self, states: Tensor) -> Tensor:
        left = states.unsqueeze(2).expand(-1, -1, states.size(1), -1)
        right = states.unsqueeze(1).expand(-1, states.size(1), -1, -1)
        return torch.cat((left, right, left - right, left * right), dim=-1)

    def forward(self, states: Tensor, *, event_budget: int | None = None) -> FieldOutput:
        if states.ndim != 3 or states.size(-1) != self.width:
            raise ValueError(f"expected [batch, slots, {self.width}]")
        if states.size(1) < 2:
            raise ValueError("at least two slots are required")
        budget = self.max_events if event_budget is None else event_budget
        if budget < 0:
            raise ValueError("event_budget must be non-negative")

        current = states
        batch, slots, _ = current.shape
        trace = []
        for _ in range(budget):
            pair = self._pair_features(current)
            pair_repr = self.pair_encoder(pair)
            scores = self.residual_probe(pair_repr).squeeze(-1)
            eye = torch.eye(slots, device=current.device, dtype=torch.bool)
            scores = scores.masked_fill(eye.unsqueeze(0), torch.finfo(scores.dtype).min)
            weights = torch.softmax(scores / self.temperature, dim=-1)
            weights = weights / weights.sum(dim=(-1, -2), keepdim=True).clamp_min(1e-8)

            gates = torch.sigmoid(self.write_gate(pair_repr))
            left_delta = gates[..., :1] * pair_repr[..., :self.width]
            right_delta = gates[..., 1:] * pair_repr[..., self.width:]
            left_delta = torch.einsum("bij,bijd->bid", weights, left_delta)
            right_delta = torch.einsum("bij,bijd->bjd", weights, right_delta)
            current = self.norm(current + left_delta + right_delta)
            trace.append(scores.amax(dim=(-1, -2)))

        event_scores = (torch.stack(trace, dim=1) if trace
                        else current.new_zeros((batch, 0)))
        return FieldOutput(current, event_scores, budget)


class NovaTinyModel(nn.Module):
    """Small masked-token prediction model for architecture experiments.

    It is not autoregressive: use masked-token training so each position may
    exchange information with other visible positions without future leakage.
    """

    def __init__(self, vocab_size: int, width: int = 128,
                 max_events: int = 16, max_positions: int = 256):
        super().__init__()
        self.token_embedding = nn.Embedding(vocab_size, width)
        self.position_embedding = nn.Embedding(max_positions, width)
        self.field = PairRewriteField(width, max_events=max_events)
        self.final_norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, vocab_size, bias=False)
        self.output.weight = self.token_embedding.weight

    def forward(self, token_ids: Tensor, *, event_budget: int | None = None):
        if token_ids.ndim != 2:
            raise ValueError("token_ids must have shape [batch, sequence]")
        _, length = token_ids.shape
        if length > self.position_embedding.num_embeddings:
            raise ValueError("sequence exceeds max_positions")
        positions = torch.arange(length, device=token_ids.device)
        states = self.token_embedding(token_ids) + self.position_embedding(positions)[None]
        result = self.field(states, event_budget=event_budget)
        logits = self.output(self.final_norm(result.states))
        return logits, result
