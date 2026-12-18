import unittest

import torch

from guard import select_safe_update


class PreCommitGuardTests(unittest.TestCase):
    def test_accepts_full_update_when_no_probe_regresses(self):
        current = {"w": torch.tensor([0.0])}
        delta = {"w": torch.tensor([1.0])}

        def evaluate(params):
            return {"old_skill": float((params["w"] - 1.0).square().item())}

        result = select_safe_update(current, delta, evaluate, {"old_skill": 0.0})
        self.assertTrue(result.accepted)
        self.assertEqual(result.scale, 1.0)
        self.assertAlmostEqual(result.parameters["w"].item(), 1.0)

    def test_backtracks_until_protected_loss_is_safe(self):
        current = {"w": torch.tensor([0.0])}
        delta = {"w": torch.tensor([2.0])}

        def evaluate(params):
            w = params["w"].item()
            return {"capability_a": w ** 2, "capability_b": (w - 1.0) ** 2}

        result = select_safe_update(current, delta, evaluate,
                                    {"capability_a": 0.01, "capability_b": 10.0},
                                    max_backtracks=6)
        self.assertTrue(result.accepted)
        self.assertLessEqual(result.candidate_losses["capability_a"], 0.01)

    def test_rejects_update_and_preserves_original_parameters(self):
        current = {"w": torch.tensor([0.0])}
        delta = {"w": torch.tensor([2.0])}

        def evaluate(params):
            return {"protected": float(params["w"].square().item())}

        result = select_safe_update(current, delta, evaluate, {"protected": 0.0},
                                    max_backtracks=2)
        self.assertFalse(result.accepted)
        self.assertEqual(result.scale, 0.0)
        self.assertEqual(result.parameters["w"].item(), 0.0)
        self.assertEqual(current["w"].item(), 0.0)

    def test_rejects_mismatched_parameter_keys(self):
        with self.assertRaises(ValueError):
            select_safe_update({"w": torch.tensor([0.0])},
                               {"other": torch.tensor([1.0])},
                               lambda _: {"skill": 0.0}, {"skill": 0.0})


if __name__ == "__main__":
    unittest.main()
