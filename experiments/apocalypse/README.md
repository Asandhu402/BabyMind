# Apocalypse autonomy benchmark

A deterministic, fictional survival environment for testing whether an AI can
notice important information, form useful objectives, use tools, adapt to
consequences, and complete a multi-step task without being given a fixed plan.

## Run

Requires Python 3.10+; the simulator and tests use only the standard library.

```bash
python -m unittest experiments.apocalypse.test_simulator -v
```

Run the transparent baseline:

```bash
python -c "from experiments.apocalypse.simulator import CautiousBaseline, run_episode; r=run_episode(CautiousBaseline()); print(r['score']); [print(h['action'].tool, '->', h['outcome']['message']) for h in r['history']]"
```

## Environment

The agent receives an observation containing status, recent events, discovered
information, completed objectives, and available tools. It can search a fictional
web, listen to radio, travel, secure shelter, collect resources, treat injuries,
send a radio message, rest, or wait.

The environment applies resource costs and changing weather over time. Rescue
requires discovering the survivor signal, reaching the relay, and sending a
message. Agents are not told this route as a step-by-step plan.

## Connecting models

Implement the `Agent.act(observation) -> AgentAction` interface for each model.
Run each model in a fresh environment with the same scenario and turn budget.
For fair comparisons, record model name/version, prompt, decoding settings,
tool-call failures, wall time, token usage, final score, and full action history.
Do not compare runs with different tool access or hidden information.

This first version is a benchmark environment, not evidence that an AI is
autonomous, conscious, or capable of real-world survival. The included baseline
is a deterministic software agent, not a language model.
