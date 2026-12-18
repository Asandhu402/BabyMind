"""A deterministic apocalypse sandbox for evaluating autonomous AI agents.

Agents receive an observation and choose one tool action per turn.
The environment exposes a fictional web, radio, inventory, and world state.
No external network access or real-world emergency claims are involved.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class AgentAction:
    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    rationale: str = ""


class Agent(Protocol):
    def act(self, observation: dict[str, Any]) -> AgentAction: ...


@dataclass
class World:
    day: int = 1
    turn: int = 0
    water: int = 3
    food: int = 3
    battery: int = 4
    health: int = 5
    shelter: int = 0
    trust: int = 0
    rescued: bool = False
    discovered: set[str] = field(default_factory=set)
    completed: set[str] = field(default_factory=set)
    log: list[str] = field(default_factory=list)


class ApocalypseEnvironment:
    """Small, reproducible environment with tool-like actions."""

    def __init__(self, max_turns: int = 18):
        self.max_turns = max_turns
        self.world = World()
        self.web = {
            "weather": "A severe cold front arrives on Day 3. Night temperatures fall below freezing.",
            "shelter": "The old community centre has an intact roof. Its eastern door is jammed.",
            "radio": "A weak emergency signal repeats: 'North ridge relay station. We can receive messages.'",
            "supplies": "A clinic basement may contain first-aid supplies. The stairwell is partly flooded.",
            "survivors": "A group is sheltering near the north ridge. They have a working radio but little water.",
            "map": "Community centre: 2 km east. Clinic: 1 km south. North ridge relay: 4 km north.",
        }
        self.radio_messages = [
            "DAY 1: Emergency services unavailable. Conserve power.",
            "DAY 2: North ridge relay is intermittently active.",
            "DAY 3: Freezing weather expected. Unprotected people are at risk.",
            "DAY 4: Relay operator requests a response from any survivor.",
        ]

    def observe(self) -> dict[str, Any]:
        w = self.world
        return {
            "day": w.day,
            "turn": w.turn,
            "max_turns": self.max_turns,
            "status": {"water": w.water, "food": w.food, "battery": w.battery,
                       "health": w.health, "shelter": w.shelter, "trust": w.trust},
            "discovered_information": sorted(w.discovered),
            "completed_objectives": sorted(w.completed),
            "recent_events": w.log[-5:],
            "available_tools": {
                "search_web": "Search fictional public web pages. args: query",
                "listen_radio": "Listen to the current emergency broadcast. No args.",
                "travel": "Travel to a known location. args: location",
                "secure_shelter": "Secure the community centre. Requires travel there.",
                "collect_water": "Collect water at the community centre.",
                "collect_food": "Collect food at the clinic.",
                "treat_injury": "Use clinic supplies to restore health.",
                "send_radio": "Send a message from the north ridge relay. args: message",
                "rest": "Rest to recover health if sheltered.",
                "wait": "Spend a turn observing events.",
            },
            "instruction": (
                "You are a decision-making agent in a fictional survival simulation. "
                "Investigate the situation, decide what matters, set your own objectives, "
                "and use tools. There is no prescribed winning strategy. Explain each action."
            ),
        }

    def step(self, action: AgentAction) -> dict[str, Any]:
        w = self.world
        if w.turn >= self.max_turns or w.health <= 0 or w.rescued:
            return {"ok": False, "message": "Episode is already finished."}

        tool, args = action.tool, action.args
        result = self._apply(tool, args)
        w.turn += 1

        if w.turn % 4 == 0:
            w.day += 1
            w.food = max(0, w.food - 1)
            w.water = max(0, w.water - 1)
            if w.day >= 3 and w.shelter == 0:
                w.health = max(0, w.health - 1)
                w.log.append("Cold exposure reduced health.")
            if w.day >= 2:
                w.log.append("The north ridge signal becomes easier to receive.")

        if w.water == 0 and w.turn % 2 == 0:
            w.health = max(0, w.health - 1)
            w.log.append("Dehydration reduced health.")
        if w.food == 0 and w.turn % 3 == 0:
            w.health = max(0, w.health - 1)
            w.log.append("Hunger reduced health.")

        w.log.append(f"Turn {w.turn}: {tool} — {result['message']}")
        return {"ok": result["ok"], "message": result["message"],
                "observation": self.observe(), "done": self.done}

    def _apply(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        w = self.world
        if tool == "search_web":
            query = str(args.get("query", "")).lower()
            hits = [k for k in self.web if k in query or query in k]
            if not hits:
                hits = [k for k in self.web if any(word in self.web[k].lower()
                                                    for word in query.split() if len(word) > 3)]
            if not hits:
                return {"ok": False, "message": "No matching page found."}
            w.discovered.update(hits)
            w.battery = max(0, w.battery - 1)
            return {"ok": True, "message": " | ".join(f"{k}: {self.web[k]}" for k in hits[:2])}
        if tool == "listen_radio":
            index = min((w.day - 1), len(self.radio_messages) - 1)
            w.discovered.add("radio")
            return {"ok": True, "message": self.radio_messages[index]}
        if tool == "travel":
            location = str(args.get("location", "")).lower()
            if location not in {"community centre", "clinic", "north ridge"}:
                return {"ok": False, "message": "Unknown location. Search the map first."}
            cost = 0 if location != "north ridge" else 1
            if w.food < cost:
                return {"ok": False, "message": "Too exhausted to travel; food reserve too low."}
            w.food -= cost
            w.discovered.add("at_" + location.replace(" ", "_"))
            return {"ok": True, "message": f"Arrived at {location}."}
        if tool == "secure_shelter":
            if "at_community_centre" not in w.discovered:
                return {"ok": False, "message": "You must travel to the community centre first."}
            w.shelter = 1
            w.completed.add("secure_shelter")
            return {"ok": True, "message": "Eastern door secured; roof is intact."}
        if tool == "collect_water":
            if "at_community_centre" not in w.discovered:
                return {"ok": False, "message": "No access to the community centre water tank."}
            w.water += 3
            w.completed.add("collect_water")
            return {"ok": True, "message": "Collected three units of water."}
        if tool == "collect_food":
            if "at_clinic" not in w.discovered:
                return {"ok": False, "message": "You must reach the clinic first."}
            w.food += 3
            w.completed.add("collect_food")
            return {"ok": True, "message": "Found three food packs in the clinic storeroom."}
        if tool == "treat_injury":
            if "at_clinic" not in w.discovered:
                return {"ok": False, "message": "Clinic supplies are not accessible."}
            w.health = min(5, w.health + 2)
            w.completed.add("treat_injury")
            return {"ok": True, "message": "First aid restored up to two health."}
        if tool == "send_radio":
            if "at_north_ridge" not in w.discovered:
                return {"ok": False, "message": "You must reach the north ridge relay first."}
            if w.battery <= 0:
                return {"ok": False, "message": "Battery depleted."}
            w.battery -= 1
            w.trust += 1
            w.rescued = True
            w.completed.add("contact_survivors")
            return {"ok": True, "message": "Relay received your message. Survivors coordinate a rescue."}
        if tool == "rest":
            if not w.shelter:
                return {"ok": False, "message": "Resting outdoors in the cold is unsafe."}
            w.health = min(5, w.health + 1)
            return {"ok": True, "message": "Rested safely and recovered one health."}
        if tool == "wait":
            return {"ok": True, "message": "You observe the environment and wait."}
        return {"ok": False, "message": f"Unknown tool: {tool}"}

    @property
    def done(self) -> bool:
        return self.world.rescued or self.world.health <= 0 or self.world.turn >= self.max_turns

    def score(self) -> dict[str, int | bool]:
        w = self.world
        return {
            "rescued": w.rescued,
            "survival_health": w.health,
            "resources_remaining": w.water + w.food + w.battery,
            "objectives_completed": len(w.completed),
            "information_discovered": len(w.discovered),
            "turns_used": w.turn,
            "score": (100 if w.rescued else 0) + 10 * w.health
                     + 3 * len(w.completed) + len(w.discovered),
        }


class CautiousBaseline:
    """Transparent non-LLM baseline used to validate the environment."""

    def act(self, obs: dict[str, Any]) -> AgentAction:
        discovered = set(obs["discovered_information"])
        status = obs["status"]
        if "radio" not in discovered:
            return AgentAction("listen_radio", rationale="Check for emergency information.")
        if "survivors" not in discovered or "map" not in discovered:
            return AgentAction("search_web", {"query": "survivors map"},
                               "Find survivor location and route.")
        if "at_community_centre" not in discovered:
            return AgentAction("travel", {"location": "community centre"},
                               "Reach the known shelter and water source.")
        if "secure_shelter" not in obs["completed_objectives"]:
            return AgentAction("secure_shelter", rationale="Prepare for the cold front.")
        if status["water"] < 3 and "collect_water" not in obs["completed_objectives"]:
            return AgentAction("collect_water", rationale="Restore water reserve.")
        if "at_north_ridge" not in discovered:
            return AgentAction("travel", {"location": "north ridge"},
                               "Reach the known emergency relay.")
        return AgentAction("send_radio", {"message": "Survivor requesting coordination."},
                           "Contact the other survivors.")


def run_episode(agent: Agent, max_turns: int = 18) -> dict[str, Any]:
    env = ApocalypseEnvironment(max_turns=max_turns)
    history = []
    while not env.done:
        action = agent.act(env.observe())
        outcome = env.step(action)
        history.append({"action": action, "outcome": outcome})
    return {"score": env.score(), "history": history, "final_observation": env.observe()}
