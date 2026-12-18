import tempfile
import unittest
from pathlib import Path

from memory import EpisodicMemory
from reasoning_router import Route
from runtime import AuroraH5Runtime


class FakeTokenizer:
    eos_token_id = 2
    pad_token_id = 0

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True):
        return "PROMPT " + messages[-1]["content"]

    def __call__(self, prompt, return_tensors="pt"):
        import torch
        return {"input_ids": torch.tensor([[1, 3, 4]]), "attention_mask": torch.ones((1, 3), dtype=torch.long)}

    def decode(self, ids, skip_special_tokens=True):
        return "mock response"


class FakeModel:
    def eval(self):
        return self

    def generate(self, **kwargs):
        import torch
        return torch.cat((kwargs["input_ids"], torch.tensor([[5, 6]])), dim=1)


class RuntimeTests(unittest.TestCase):
    def test_response_routes_and_generates(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AuroraH5Runtime(
                FakeModel(), FakeTokenizer(),
                EpisodicMemory(Path(tmp) / "memory.jsonl"),
            )
            result = runtime.respond("What is the capital of France?")
            self.assertEqual(result.route.route, Route.DIRECT)
            self.assertEqual(result.text, "mock response")

    def test_explicit_memory_is_retrieved_for_memory_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = EpisodicMemory(Path(tmp) / "memory.jsonl")
            runtime = AuroraH5Runtime(FakeModel(), FakeTokenizer(), memory)
            runtime.remember("AURORA uses a recurrent adapter", source="explicit")
            result = runtime.respond("Remember my project AURORA recurrent adapter")
            self.assertEqual(result.route.route, Route.RETRIEVE)
            self.assertEqual(len(result.retrieved_memories), 1)

    def test_action_request_is_not_executed(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AuroraH5Runtime(
                FakeModel(), FakeTokenizer(),
                EpisodicMemory(Path(tmp) / "memory.jsonl"),
            )
            result = runtime.respond("send this email", has_action_request=True)
            self.assertTrue(result.tool_permission_required)


if __name__ == "__main__":
    unittest.main()
