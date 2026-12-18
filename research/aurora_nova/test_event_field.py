import unittest

import torch

from research.aurora_nova.event_field import NovaTinyModel, PairRewriteField


class EventFieldTests(unittest.TestCase):
    def test_shape_and_event_budget(self):
        model = PairRewriteField(width=16, max_events=3)
        x = torch.randn(2, 5, 16)
        result = model(x)
        self.assertEqual(result.states.shape, x.shape)
        self.assertEqual(result.events_used, 3)
        self.assertEqual(result.event_scores.shape, (2, 3))

    def test_zero_events_is_identity(self):
        model = PairRewriteField(width=8, max_events=5)
        x = torch.randn(2, 4, 8)
        result = model(x, event_budget=0)
        self.assertTrue(torch.equal(result.states, x))
        self.assertEqual(result.events_used, 0)

    def test_gradients_flow(self):
        model = NovaTinyModel(vocab_size=31, width=16, max_events=2, max_positions=12)
        tokens = torch.randint(0, 31, (2, 7))
        logits, result = model(tokens)
        loss = logits[:, :-1].float().square().mean()
        loss.backward()
        grads = [p.grad for p in model.parameters() if p.requires_grad]
        self.assertTrue(any(g is not None and torch.isfinite(g).all() for g in grads))
        self.assertEqual(logits.shape, (2, 7, 31))
        self.assertEqual(result.events_used, 2)

    def test_does_not_mutate_input(self):
        model = PairRewriteField(width=8, max_events=2)
        x = torch.randn(1, 3, 8)
        before = x.clone()
        _ = model(x)
        self.assertTrue(torch.equal(x, before))


if __name__ == "__main__":
    unittest.main()
