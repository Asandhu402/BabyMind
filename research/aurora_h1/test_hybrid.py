"""CPU unit test for the hybrid pathway without downloading a language model."""
from types import SimpleNamespace

import torch
from torch import nn

from aurora_h1 import AuroraH1ForCausalLM


class TinyBackbone(nn.Module):
    def __init__(self, vocab=41, hidden=24):
        super().__init__()
        self.embed = nn.Embedding(vocab, hidden)
        self.head = nn.Linear(hidden, vocab, bias=False)

    def get_input_embeddings(self):
        return self.embed

    def forward(self, inputs_embeds, attention_mask=None, labels=None, **kwargs):
        logits = self.head(inputs_embeds)
        loss = None
        if labels is not None:
            loss = nn.functional.cross_entropy(
                logits[:, :-1, :].reshape(-1, logits.size(-1)),
                labels[:, 1:].reshape(-1),
                ignore_index=-100,
            )
        return SimpleNamespace(logits=logits, loss=loss)


def main():
    torch.manual_seed(7)
    backbone = TinyBackbone()
    model = AuroraH1ForCausalLM(backbone)
    ids = torch.randint(0, 41, (2, 9))
    mask = torch.ones_like(ids)
    labels = ids.clone()
    out = model(input_ids=ids, attention_mask=mask, labels=labels)
    assert out.logits.shape == (2, 9, 41)
    assert torch.isfinite(out.loss)
    out.loss.backward()
    trainable = [p for p in model.fusion.parameters() if p.requires_grad]
    assert all(p.grad is not None for p in trainable)
    assert all(not p.requires_grad for p in model.backbone.parameters())
    print("PASS: hybrid forward, finite causal loss, adapter gradients, frozen backbone")


if __name__ == "__main__":
    main()
