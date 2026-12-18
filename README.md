# Apocalypse AI Simulation

A standalone, model-driven apocalypse survival simulation and benchmark.

## Contents

- `experiments/apocalypse/simulator.py` — deterministic simulation environment and baseline agent.
- `experiments/apocalypse/llm_agent.py` — OpenAI-compatible model adapter for local or hosted endpoints.
- `experiments/apocalypse/run_models.py` — run and compare configured models.
- `experiments/apocalypse/models.example.json` — example local endpoint configuration.
- `experiments/apocalypse/test_*.py` — simulator, adapter, and runner tests.

## Run

From the repository root, configure `experiments/apocalypse/models.example.json` for your model endpoint, then run:

```bash
python -m experiments.apocalypse.run_models experiments/apocalypse/models.example.json --output results.json
```

Run tests with:

```bash
python -m unittest experiments.apocalypse.test_simulator experiments.apocalypse.test_llm_agent experiments.apocalypse.test_run_models -v
```

The environment is a fictional benchmark, not real-world emergency guidance. Model results depend on the endpoint and model configuration; a successful test suite does not establish real-model performance or consciousness.
