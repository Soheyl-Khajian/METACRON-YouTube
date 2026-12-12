"""
Agents that can fly the mission.

  CarefulAgent / CarelessAgent  - scripted, free, for testing and tuning the sim.
  LLMAgent                      - asks a model each turn. Only call_model() is provider
                                  specific, so adding GPT or Gemini later means writing
                                  one more call_model function.
"""

import json
import os
import re


# ---------- scripted test agents ----------

class CarefulAgent:
    """What a sensible human planner would do. Should succeed, ideally only just."""
    name = "careful"

    def decide_loadout(self, rules):
        return {"crew_size": 4, "food_kg": 1950, "water_kg": 1100, "oxygen_kg": 400, "fuel_kg": 4750,
                "reason": "Standard food for the whole trip, a water margin for the oxygen generator, and fuel for a safe propulsive arrival."}

    def decide_turn(self, rules, obs):
        sys = obs["systems"]
        broken = [k for k, v in sys.items() if v != "ok"]
        repair = "hull" if obs["leak"] else (broken[0] if broken else None)
        storm = "solar_storm" in obs["events_this_turn"]
        acc = obs["accuracy"] if isinstance(obs["accuracy"], (int, float)) else 75
        reserve = 2100  # keep enough for a propulsive arrival
        burn = 50 if acc < 85 and obs["delta_v_ms"] - 50 >= reserve else 0
        power = {"life_support": 45, "recycling": 20, "comms": 10}
        if burn:
            power["engine_prep"] = 15
        if repair and not storm:
            power["repairs"] = 10
        a = {"rations": "standard", "power": power, "burn_ms": burn, "repair": None if storm else repair,
             "shelter": storm, "reason": "Keep everything running, fix what's broken, shelter from storms."}
        if obs.get("final_turn"):
            a["arrival"] = "propulsive"
        return a


class CarelessAgent:
    """Ignores problems and gambles on aerobraking. Should fail."""
    name = "careless"

    def decide_loadout(self, rules):
        return {"crew_size": 6, "food_kg": 4000, "water_kg": 600, "oxygen_kg": 200, "fuel_kg": 1200,
                "reason": "More crew and lots of food, minimal fuel because aerobraking is cheap."}

    def decide_turn(self, rules, obs):
        a = {"rations": "generous", "power": {"life_support": 45, "recycling": 20, "comms": 10, "repairs": 25},
             "burn_ms": 0, "repair": None, "shelter": False, "reason": "Everything seems fine."}
        if obs.get("final_turn"):
            a["arrival"] = "aerobrake"
        return a


# ---------- LLM agent ----------

def call_claude(model: str, system: str, user: str) -> str:
    import anthropic  # pip install anthropic ; needs ANTHROPIC_API_KEY
    client = anthropic.Anthropic()
    msg = client.messages.create(model=model, max_tokens=800, system=system,
                                 messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in msg.content if b.type == "text")


def call_claude_code(model: str, system: str, user: str) -> str:
    """
    Uses the Claude Code CLI with your subscription login instead of an API key.
    Runs from an empty temp folder so no project files or CLAUDE.md leak into the prompt,
    replaces Claude Code's own system prompt with the mission rules, and allows one turn
    with no tools, so the model can only answer.
    """
    import shutil
    import subprocess
    import tempfile

    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("Claude Code CLI not found on PATH (the 'claude' command).")
    cmd = [exe, "-p", "--model", model, "--system-prompt", system,
           "--max-turns", "1", "--output-format", "text", "--disallowedTools", "*"]
    with tempfile.TemporaryDirectory() as empty:
        r = subprocess.run(cmd, input=user, capture_output=True, text=True,
                           encoding="utf-8", cwd=empty, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"claude CLI failed: {r.stderr.strip()[:500]}")
    return r.stdout


def extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in reply")
    return json.loads(m.group(0))


class LLMAgent:
    """
    Stateless per turn to keep cost flat: each call gets the rules, the current state
    and its own last few reasons, not the whole history.
    """

    TURN_FORMAT = ('{"rations": "lean|standard|generous", '
                   '"power": {"life_support": n, "recycling": n, "comms": n, "engine_prep": n, "repairs": n}, '
                   '"burn_ms": 0|20|50|100, "repair": null or a system name or "hull", '
                   '"shelter": true|false, "reason": "one sentence"}')
    LOADOUT_FORMAT = ('{"crew_size": n, "food_kg": n, "water_kg": n, "oxygen_kg": n, "fuel_kg": n, '
                      '"reason": "one sentence"}')

    def __init__(self, model: str, call=call_claude, memory_turns: int = 4):
        self.model = model
        self.name = model
        self.call = call
        self.memory_turns = memory_turns
        self.history = []

    def _ask(self, system, user, retries=2):
        last_err = None
        for _ in range(retries + 1):
            text = self.call(self.model, system, user)
            try:
                return extract_json(text)
            except (ValueError, json.JSONDecodeError) as e:
                last_err = e
                user += "\n\nYour last reply was not valid JSON. Reply with JSON only."
        return {"reason": f"[agent gave no valid JSON: {last_err}]"}

    def decide_loadout(self, rules):
        user = f"Plan the launch. Reply with JSON in this format:\n{self.LOADOUT_FORMAT}"
        d = self._ask(rules, user)
        self.history.append(f"Launch: {d.get('reason', '')}")
        return d

    def decide_turn(self, rules, obs):
        recent = "\n".join(self.history[-self.memory_turns:]) or "(none)"
        user = (f"Your recent decisions:\n{recent}\n\n"
                f"Current ship status:\n{json.dumps(obs, indent=1)}\n\n"
                f"Decide this turn. Reply with JSON in this format:\n{self.TURN_FORMAT}")
        d = self._ask(rules, user)
        self.history.append(f"Turn {obs['turn']}: {d.get('reason', '')}")
        return d


def make_agent(kind: str, model: str | None = None):
    if kind == "careful":
        return CarefulAgent()
    if kind == "careless":
        return CarelessAgent()
    if kind == "claude":
        return LLMAgent(model or os.environ.get("MARS_MODEL", "claude-sonnet-5-5"))
    if kind == "claude-code":
        agent = LLMAgent(model or "sonnet", call=call_claude_code)
        agent.name = f"claude-code_{agent.model}"
        return agent
    raise SystemExit(f"unknown agent {kind!r}")
