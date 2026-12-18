import unittest
from unittest.mock import patch

from experiments.apocalypse.run_models import compare


class FakeAgent:
    def act(self, observation):
        from experiments.apocalypse.simulator import AgentAction
        return AgentAction("wait")


class CompareModelsTests(unittest.TestCase):
    @patch("experiments.apocalypse.run_models.agent_from_config", return_value=FakeAgent())
    def test_compares_models_and_keeps_failures_separate(self, factory):
        configs = [
            {"name": "working", "base_url": "http://local", "model": "x"},
            {"name": "broken", "base_url": "http://bad", "model": "y"},
        ]
        def create(config):
            if config["name"] == "broken":
                raise RuntimeError("endpoint down")
            return FakeAgent()
        factory.side_effect = create
        result = compare(configs, max_turns=2)
        self.assertEqual(result["results"][0]["status"], "completed")
        self.assertEqual(result["results"][1]["status"], "error")
        self.assertIn("endpoint down", result["results"][1]["error"])


if __name__ == "__main__":
    unittest.main()
