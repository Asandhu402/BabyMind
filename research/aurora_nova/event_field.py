"""AURORA-NOVA: event-driven pair-rewrite computation.

A minimal, untrained research prototype. It uses neither attention nor a
fixed stack of neural layers. Sequence positions are mutable state slots;
computation is a sequence of dynamically selected local rewrite events.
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
    """Repeatedly rewrite the most unresolved pair of state slots.

    Input:  [batch, slots, width]
    Output: same shape, plus event trace.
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

        # Shared local rewrite rule, reused for every event and every pair.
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
        # [B, N, N, 4D]: left, right, difference, product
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
        events_used = 0

        for _ in range(budget):
            pair = self._pair_features(current)
            pair_repr = self.pair_encoder(pair)
            scores = self.residual_probe(pair_repr).squeeze(-1)

            # Do not select self-interactions.
            eye = torch.eye(slots, device=current.device, dtype=torch.bool)
            scores = scores.masked_fill(eye.unsqueeze(0), torch.finfo(scores.dtype).min)

            flat_index = scores.reshape(batch, -1).argmax(dim=-1)
            left_index = flat_index // slots
            right_index = flat_index % slots
            batch_index = torch.arange(batch, device=current.device)

            chosen_repr = pair_repr[batch_index, left_index, right_index]
            update = self.pair_encoder[-1](self.pair_encoder[1](
                self.pair_encoder[0](
                    pair[batch_index, left_index, right_index]
                )
            ))
            gates = torch.sigmoid(self.write_gate(update))

            left_old = current[batch_index, left_index]
            right_old = current[batch_index, right_index]
            left_new = self.norm(left_old + gates[:, :1] * update[:, :self.width])
            right_new = self.norm(right_old + gates[:, 1:] * update[:, self.width:])

            # Functional scatter avoids mutating the caller's input tensor.
            next_states = current.clone()
            next_states[batch_index, left_index] = left_new
            next_states[batch_index, right_index] = right_new
            current = next_states

            trace.append(scores.max(dim=-1).values)
            events_used += 1

        if trace:
            event_scores = torch.stack(trace, dim=1)
        else:
            event_scores = current.new_zeros((batch, 0))
        return FieldOutput(current, event_scores, events_used)


class NovaTinyLM(nn.Module):
    """Tiny causal language-model head around the event-driven field.

    This is a prototype for architecture experiments, not a pretrained model.
    """

    def __init__(
        self,
        vocab_size: int,
        width: int = 128,
        max_events: int = 16,
        max_positions: int = 256,
    ):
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
        batch, length = token_ids.shape
        if length > self.position_embedding.num_embeddings:
            raise ValueError("sequence exceeds max_positions")
        positions = torch.arange(length, device=token_ids.device)
        states = self.token_embedding(token_ids) + self.position_embedding(positions)[None]
        result = self.field(states, event_budget=event_budget)
        logits = self.output(self.final_norm(result.states))
        return logits, result
