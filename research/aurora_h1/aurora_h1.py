"""AURORA-H1: pretrained causal LM + recurrent adaptive embedding pathway.

Research prototype. The backbone must accept inputs_embeds in its forward method.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import torch
from torch import nn


@dataclass
class AuroraH1Config:
    hidden_size: int
    recurrent_layers: int = 1
    dropout: float = 0.05
    residual_scale: float = 0.1


class AdaptiveRecurrentFusion(nn.Module):
    """A GRU pathway with a learned per-token gate and residual fusion."""

    def __init__(self, config: AuroraH1Config) -> None:
        super().__init__()
        h = config.hidden_size
        self.recurrent = nn.GRU(
            input_size=h,
            hidden_size=h,
            num_layers=config.recurrent_layers,
            batch_first=True,
            dropout=config.dropout if config.recurrent_layers > 1 else 0.0,
        )
        self.router = nn.Sequential(
            nn.Linear(h * 2, h),
            nn.SiLU(),
            nn.Dropout(config.dropout),
            nn.Linear(h, h),
            nn.Sigmoid(),
        )
        # Normalize only the added recurrent signal. Normalizing the whole token
        # embedding stream would shift the pretrained backbone's input distribution.
        self.recurrent_norm = nn.LayerNorm(h)
        self.residual_scale = nn.Parameter(torch.tensor(float(config.residual_scale)))

    def forward(self, embeddings: torch.Tensor,
                attention_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        recurrent, _ = self.recurrent(embeddings)
        gate = self.router(torch.cat((embeddings, recurrent), dim=-1))
        mixed = embeddings + self.residual_scale * gate * self.recurrent_norm(recurrent)
        if attention_mask is not None:
            # Preserve padding positions exactly as the incoming embeddings.
            mask = attention_mask.to(dtype=mixed.dtype).unsqueeze(-1)
            mixed = mixed * mask + embeddings * (1.0 - mask)
        return mixed


class AuroraH1ForCausalLM(nn.Module):
    """Wrap any compatible AutoModelForCausalLM with a replaceable GRU adapter."""

    def __init__(self, backbone: nn.Module, freeze_backbone: bool = True) -> None:
        super().__init__()
        self.backbone = backbone
        embedding = backbone.get_input_embeddings()
        if embedding is None or not hasattr(embedding, "embedding_dim"):
            raise ValueError("Backbone must expose get_input_embeddings().embedding_dim")
        self.hidden_size = int(embedding.embedding_dim)
        self.fusion = AdaptiveRecurrentFusion(AuroraH1Config(hidden_size=self.hidden_size))
        # Match the backbone's parameter dtype/device; otherwise a BF16/FP16
        # pretrained embedding stream cannot enter a newly-created FP32 GRU.
        self.fusion.to(device=embedding.weight.device, dtype=embedding.weight.dtype)
        if freeze_backbone:
            for parameter in self.backbone.parameters():
                parameter.requires_grad_(False)

    @classmethod
    def from_pretrained(cls, model_id: str, **kwargs) -> "AuroraH1ForCausalLM":
        from transformers import AutoModelForCausalLM
        trust_remote_code = kwargs.pop("trust_remote_code", False)
        backbone = AutoModelForCausalLM.from_pretrained(
            model_id, trust_remote_code=trust_remote_code, **kwargs
        )
        return cls(backbone=backbone, freeze_backbone=True)

    def train(self, mode: bool = True):
        super().train(mode)
        # The pretrained backbone is frozen; keep its dropout and other training
        # behavior disabled while the newly added adapter learns.
        self.backbone.eval()
        return self

    def forward(self, input_ids: torch.Tensor,
                attention_mask: Optional[torch.Tensor] = None,
                labels: Optional[torch.Tensor] = None,
                **kwargs):
        embeddings = self.backbone.get_input_embeddings()(input_ids)
        hybrid_embeddings = self.fusion(embeddings, attention_mask)
        return self.backbone(
            inputs_embeds=hybrid_embeddings,
            attention_mask=attention_mask,
            labels=labels,
            **kwargs,
        )

    @torch.no_grad()
    def generate(self, input_ids: torch.Tensor,
                 attention_mask: Optional[torch.Tensor] = None,
                 max_new_tokens: int = 64,
                 eos_token_id: Optional[int] = None) -> torch.Tensor:
        """Simple greedy decoding without KV cache; deliberately a correctness-first baseline."""
        if max_new_tokens < 1:
            return input_ids
        tokens = input_ids
        mask = attention_mask
        for _ in range(max_new_tokens):
            embeddings = self.backbone.get_input_embeddings()(tokens)
            hybrid_embeddings = self.fusion(embeddings, mask)
            outputs = self.backbone(
                inputs_embeds=hybrid_embeddings,
                attention_mask=mask,
                use_cache=False,
                return_dict=True,
            )
            next_token = outputs.logits[:, -1, :].argmax(dim=-1, keepdim=True)
            tokens = torch.cat((tokens, next_token), dim=1)
            if mask is not None:
                mask = torch.cat(
                    (mask, torch.ones_like(next_token, dtype=mask.dtype)), dim=1
                )
            if eos_token_id is not None and torch.all(next_token == eos_token_id):
                break
        return tokens

    def adapter_state_dict(self):
        return self.fusion.state_dict()

    def load_adapter_state_dict(self, state_dict):
        self.fusion.load_state_dict(state_dict)

    def save_adapter(self, path: str) -> None:
        torch.save(
            {"format": "aurora-h1-adapter-v1",
             "hidden_size": self.hidden_size,
             "fusion": self.adapter_state_dict()},
            path,
        )

    def load_adapter(self, path: str, map_location="cpu") -> None:
        payload = torch.load(path, map_location=map_location, weights_only=True)
        if payload.get("format") != "aurora-h1-adapter-v1":
            raise ValueError("Unrecognized AURORA-H1 adapter format")
        if int(payload["hidden_size"]) != self.hidden_size:
            raise ValueError(
                f"Adapter hidden size {payload['hidden_size']} != backbone size {self.hidden_size}"
            )
        self.load_adapter_state_dict(payload["fusion"])
