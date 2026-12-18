import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from io import BytesIO

from app import ModelSlot, ask_model


class PlaygroundCoreTests(unittest.TestCase):
    def test_chat_url(self):
        slot = ModelSlot("test", "http://127.0.0.1:8080/")
        self.assertEqual(slot.chat_url, "http://127.0.0.1:8080/v1/chat/completions")

    @patch("app.urllib.request.urlopen")
    def test_asks_openai_compatible_endpoint(self, urlopen):
        payload = {"choices": [{"message": {"content": "hello from local model"}}]}
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return json.dumps(payload).encode()
        urlopen.return_value = Response()
        result = ask_model(ModelSlot("demo", "http://127.0.0.1:8080"), "Say hello", "Be brief")
        self.assertEqual(result, "hello from local model")
        request = urlopen.call_args.args[0]
        sent = json.loads(request.data)
        self.assertEqual(sent["messages"][0]["role"], "system")
        self.assertEqual(sent["messages"][1]["content"], "Say hello")

    @patch("app.urllib.request.urlopen")
    def test_http_errors_are_readable(self, urlopen):
        urlopen.side_effect = HTTPError("http://localhost", 503, "busy", {}, BytesIO(b"server busy"))
        with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
            ask_model(ModelSlot("demo", "http://127.0.0.1:8080"), "test")


if __name__ == "__main__":
    unittest.main()
