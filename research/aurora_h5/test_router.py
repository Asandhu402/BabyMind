import unittest

from reasoning_router import Route, route_task


class RouterTests(unittest.TestCase):
    def test_direct_task_stays_direct(self):
        self.assertEqual(route_task("What is 2 + 2?").route, Route.DIRECT)

    def test_reasoning_task_gets_more_budget(self):
        decision = route_task("Analyze why this algorithm fails")
        self.assertEqual(decision.route, Route.REASON)
        self.assertGreater(decision.reasoning_budget, 1)

    def test_planning_requires_simulator_to_claim_simulation(self):
        without = route_task("Plan a safer route", has_simulator=False)
        with_sim = route_task("Plan a safer route", has_simulator=True)
        self.assertEqual(without.route, Route.REASON)
        self.assertEqual(with_sim.route, Route.PLAN)

    def test_external_action_requires_permission(self):
        decision = route_task("Send this message", has_action_request=True)
        self.assertEqual(decision.route, Route.TOOL)
        self.assertTrue(decision.require_tool_permission)


if __name__ == "__main__":
    unittest.main()
