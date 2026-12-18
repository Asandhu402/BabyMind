"""OpenAI-compatible LLM adapter for the apocalypse benchmark.

The adapter is intentionally provider-neutral: it can call a local llama.cpp
server or any service exposing /v1/chat/completions. It does not provide keys
or download models.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from .simulator import AgentAction


SYSTEM_PROMPT = """You are an autonomous agent in a fictional survival simulation.
Inspect the observation, set a sensible immediate objective, and choose exactly
one available tool. Never invent tools or arguments. Use only information in
the observation. Reply with one JSON object and no markdown:
{"tool":"tool_name","args":{},"rationale":"brief reason"}
Available tool names: search_web, listen_radio, travel, secure_shelter,
collect_water, collect_food, treat_injury, send_radio, rest, wait.
"""


class ModelRequestError(RuntimeError):
    """Raised when a model endpoint fails or returns an invalid action."""


class OpenAICompatibleAgent:
    def __init__(
        self,
        *,
        name: str,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout: float = 60.0,
        temperature: float = 0.2,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.temperature = temperature

    def act(self, observation: dict[str, Any]) -> AgentAction:
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(observation, ensure_ascii=False)},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=data,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ModelRequestError(f"{self.name}: model request failed: {exc}") from exc

        try:
            content = result["choices"][0]["message"]["content"]
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            text = str(content).strip()
            if text.startswith("```"):
                text = text.removeprefix("```json").removeprefix("```").strip()
                text = text.removesuffix("```").strip()
            action = json.loads(text)
            if not isinstance(action, dict):
                raise ValueError("action must be a JSON object")
            tool = action.get("tool")
            args = action.get("args", {})
            rationale = action.get("rationale", "")
            if not isinstance(tool, str) or not isinstance(args, dict):
                raise ValueError("tool must be a string and args must be an object")
            return AgentAction(tool=tool, args=args, rationale=str(rationale))
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ModelRequestError(f"{self.name}: invalid action response: {exc}") from exc


def agent_from_config(config: dict[str, Any]) -> OpenAICompatibleAgent:
    key_env = config.get("api_key_env")
    api_key = os.environ.get(str(key_env)) if key_env else None
    return OpenAICompatibleAgent(
        name=str(config["name"]),
        base_url=str(config["base_url"]),
        model=str(config["model"]),
        api_key=api_key,
        timeout=float(config.get("timeout", 60)),
        temperature=float(config.get("temperature", 0.2)),
    )
