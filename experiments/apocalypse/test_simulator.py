import unittest

from experiments.apocalypse.simulator import (
    AgentAction, ApocalypseEnvironment, CautiousBaseline, run_episode,
)


class ApocalypseTests(unittest.TestCase):
    def test_web_search_reveals_information_and_costs_battery(self):
        env = ApocalypseEnvironment()
        before = env.world.battery
        result = env.step(AgentAction("search_web", {"query": "weather"}))
        self.assertTrue(result["ok"])
        self.assertIn("weather", env.world.discovered)
        self.assertEqual(env.world.battery, before - 1)

    def test_cannot_secure_shelter_without_travelling(self):
        env = ApocalypseEnvironment()
        result = env.step(AgentAction("secure_shelter"))
        self.assertFalse(result["ok"])
        self.assertEqual(env.world.shelter, 0)

    def test_episode_is_reproducible_and_scored(self):
        first = run_episode(CautiousBaseline())
        second = run_episode(CautiousBaseline())
        self.assertEqual(first["score"], second["score"])
        self.assertIn("rescued", first["score"])
        self.assertGreater(first["score"]["turns_used"], 0)

    def test_radio_rescue_requires_relay_location(self):
        env = ApocalypseEnvironment()
        result = env.step(AgentAction("send_radio", {"message": "help"}))
        self.assertFalse(result["ok"])
        self.assertFalse(env.world.rescued)


if __name__ == "__main__":
    unittest.main()
