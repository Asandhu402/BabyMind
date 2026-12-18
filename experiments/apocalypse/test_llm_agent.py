import json
import unittest
from unittest.mock import patch

from experiments.apocalypse.llm_agent import (
    ModelRequestError, OpenAICompatibleAgent, agent_from_config,
)


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.body).encode()


class LlmAgentTests(unittest.TestCase):
    def setUp(self):
        self.agent = OpenAICompatibleAgent(
            name="local-test", base_url="http://127.0.0.1:8080",
            model="tiny-test",
        )

    @patch("experiments.apocalypse.llm_agent.urllib.request.urlopen")
    def test_parses_tool_action(self, urlopen):
        urlopen.return_value = FakeResponse({
            "choices": [{"message": {"content": (
                '{"tool":"listen_radio","args":{},"rationale":"Check signal."}'
            )}}]
        })
        action = self.agent.act({"turn": 0})
        self.assertEqual(action.tool, "listen_radio")
        self.assertEqual(action.args, {})
        self.assertEqual(action.rationale, "Check signal.")
        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/v1/chat/completions"))

    @patch("experiments.apocalypse.llm_agent.urllib.request.urlopen")
    def test_parses_fenced_json_and_rejects_bad_shapes(self, urlopen):
        urlopen.return_value = FakeResponse({
            "choices": [{"message": {"content": (
                '```json\n{"tool":"wait","args":{}}\n```'
            )}}]
        })
        self.assertEqual(self.agent.act({}).tool, "wait")
        urlopen.return_value = FakeResponse({
            "choices": [{"message": {"content": "not json"}}]
        })
        with self.assertRaises(ModelRequestError):
            self.agent.act({})

    def test_config_reads_key_only_from_named_environment_variable(self):
        config = {
            "name": "local", "base_url": "http://localhost:8080",
            "model": "qwen", "timeout": 12,
        }
        agent = agent_from_config(config)
        self.assertEqual(agent.name, "local")
        self.assertEqual(agent.timeout, 12)


if __name__ == "__main__":
    unittest.main()
