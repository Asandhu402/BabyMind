import tempfile
import unittest
from pathlib import Path

from controller import Evaluation, H5ImprovementController, ImprovementPolicy
from memory import EpisodicMemory
from planner import plan


class H5Tests(unittest.TestCase):
    def test_baseline_then_promote_measured_improvement(self):
        with tempfile.TemporaryDirectory() as tmp:
            controller = H5ImprovementController(
                tmp, ImprovementPolicy(min_samples=3, min_quality_gain=0.02)
            )
            controller.establish_baseline(
                {"learning_rate": 0.0002},
                Evaluation(quality=0.70, safety=0.99, samples=3),
            )
            result = controller.evaluate_candidate(
                {"learning_rate": 0.0001},
                lambda _: Evaluation(quality=0.74, safety=0.99, samples=3),
            )
            self.assertTrue(result["accepted"])
            self.assertEqual(controller.current_best()["version"], result["version"])

    def test_reject_quality_or_safety_regression(self):
        with tempfile.TemporaryDirectory() as tmp:
            controller = H5ImprovementController(
                tmp, ImprovementPolicy(min_samples=3, min_quality_gain=0.01)
            )
            controller.establish_baseline(
                {"learning_rate": 0.0002},
                Evaluation(0.70, 0.99, 3),
            )
            before = controller.current_best()["version"]
            result = controller.evaluate_candidate(
                {"learning_rate": 0.0003},
                lambda _: Evaluation(0.705, 0.80, 3),
            )
            self.assertFalse(result["accepted"])
            self.assertEqual(controller.current_best()["version"], before)

    def test_protected_fields_and_bounds_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            controller = H5ImprovementController(tmp)
            with self.assertRaises(ValueError):
                controller.validate_candidate({"safety_policy": 0})
            with self.assertRaises(ValueError):
                controller.validate_candidate({"learning_rate": 5.0})

    def test_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            controller = H5ImprovementController(
                tmp, ImprovementPolicy(min_samples=2, min_quality_gain=0.01)
            )
            base = controller.establish_baseline(
                {"learning_rate": 0.0002}, Evaluation(0.5, 1.0, 2)
            )
            promoted = controller.evaluate_candidate(
                {"learning_rate": 0.0001},
                lambda _: Evaluation(0.6, 1.0, 2),
            )
            self.assertTrue(promoted["accepted"])
            controller.rollback(base["version"])
            self.assertEqual(controller.current_best()["version"], base["version"])

    def test_memory_retrieval_keeps_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = EpisodicMemory(Path(tmp) / "episodes.jsonl")
            memory.add("Qwen hybrid recurrent adapter experiment", source="user-approved-test")
            results = memory.retrieve("recurrent adapter", limit=2)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["source"], "user-approved-test")

    def test_planner_uses_simulator_scores(self):
        result = plan(
            {"energy": 10},
            [["rest"], ["run"]],
            lambda state, actions: (state, 0.9 if actions == ("rest",) else 0.2),
        )
        self.assertEqual(result.actions, ("rest",))
        self.assertEqual(result.evaluated_sequences, 2)


if __name__ == "__main__":
    unittest.main()
