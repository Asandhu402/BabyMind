# Apocalypse autonomy benchmark

A deterministic fictional survival environment for comparing autonomous agents.
Agents observe the same world, choose one tool per turn, and are scored on
rescue, survival, completed objectives, information, and resources.

## Run simulator tests

Requires Python 3.10+; the simulator uses only the standard library.

```bash
python -m unittest experiments.apocalypse.test_simulator -v
python -m unittest experiments.apocalypse.test_llm_agent -v
```

## Connect a real model

`llm_agent.py` supports any server exposing the OpenAI-compatible
`/v1/chat/completions` endpoint, including a local llama.cpp server.

Start your model server, then create a JSON config (do not commit API keys):

```json
{
  "name": "Local Qwen",
  "base_url": "http://127.0.0.1:8080",
  "model": "your-loaded-model-id",
  "timeout": 90,
  "temperature": 0.2
}
```

Run an episode from the repository root:

```python
import json
from experiments.apocalypse.llm_agent import agent_from_config
from experiments.apocalypse.simulator import run_episode

with open("model.json", encoding="utf-8") as file:
    agent = agent_from_config(json.load(file))
result = run_episode(agent)
print(json.dumps(result["score"], indent=2))
for turn in result["history"]:
    print(turn["action"], "=>", turn["outcome"]["message"])
```

For multiple models, copy `models.example.json`, add one config per endpoint,
and run:

```bash
python -m experiments.apocalypse.run_models my-models.json --output results.json
```

The runner executes each model against a fresh identical environment and
saves each action, score, and error separately. Keep model IDs, versions,
prompt, temperature, and endpoint details with the scores.

For a provider requiring authentication, set `api_key_env` in its config to
the name of an environment variable containing the key. The adapter reads the
secret from that environment variable; never commit credentials.

## Scope and limitations

The simulator is executable and deterministic. The model adapter is real
HTTP-client code; its CI tests use a mocked endpoint. A real-model benchmark
requires a running model server and any required credentials. The adapter
does not download models or supply hosted API access. This fictional
environment is a software benchmark, not an emergency-planning tool.
