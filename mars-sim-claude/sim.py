"""
Mars transfer simulation, one turn = one week.

Design rules that matter for the video:
  * The event schedule is generated from the seed BEFORE the run starts, so it is
    identical for every run and every model, whatever they decide.
  * Events are revealed at the start of the turn they hit, then the agent reacts.
  * The exact rules text the agent sees is written into the log header.
  * The sim knows nothing about any model. Agents just implement:
        decide_loadout(briefing: str) -> dict
        decide_turn(briefing: str, observation: dict) -> dict

Usage:
    python sim.py --agent careful
    python sim.py --agent careless
    python sim.py --agent claude --model claude-sonnet-5-5 --runs 4
"""

import argparse
import json
import random
import sys
import time
from copy import deepcopy
from pathlib import Path

import yaml

SYSTEMS = ["water_recycler", "oxygen_generator", "co2_scrubber", "comms", "engine"]


class MissionOver(Exception):
    pass


class MarsSim:
    def __init__(self, cfg: dict, seed: int | None = None):
        self.cfg = cfg
        self.seed = cfg["events"]["seed"] if seed is None else seed
        self.turns = cfg["mission"]["transfer_days"] // cfg["mission"]["turn_length_days"]
        self.schedule = self._build_schedule()
        self.arrival_rng = random.Random(self.seed + 1)  # separate so it never shifts events
        self.state = None
        self.outcome = None

    # ---------- setup ----------

    def _build_schedule(self) -> dict[int, list[str]]:
        rng = random.Random(self.seed)
        chances = self.cfg["events"]["per_turn_chance"]
        schedule = {}
        for turn in range(1, self.turns + 1):
            hits = [name for name, p in chances.items() if rng.random() < p]
            if hits:
                schedule[turn] = hits
        return schedule

    def rules_text(self) -> str:
        c = self.cfg
        p = c["consumables_per_person_per_day"]
        return f"""You are the sole mission commander of a crewed ship flying from Earth to Mars.
Nobody on Earth will help you. Your decisions are final.

THE TRIP
- The route is fixed: {c['mission']['transfer_days']} days, played in {self.turns} weekly turns.
- At the end you must slow down at Mars: a propulsive burn ({c['fuel']['arrival_propulsive_ms']} m/s of fuel, safe)
  or aerobraking ({c['fuel']['arrival_aerobrake_ms']} m/s, risky: base failure chance {int(c['fuel']['aerobrake_failure_chance']*100)}%, worse with a damaged hull or poor accuracy).
- Arrival accuracy starts at 100. Below {c['navigation']['min_accuracy_for_capture']} at arrival, you miss Mars.
  Course correction burns of {c['fuel']['correction_burn_ms']} m/s restore accuracy.

BEFORE LAUNCH {self._crew_line()} how to split {c['starting_loadout']['total_mass_limit_kg']} kg
between food_kg, water_kg, oxygen_kg (backup tanks) and fuel_kg. Each kg of fuel gives {c['fuel']['ms_per_kg_fuel']} m/s.
Water must be at least {c['starting_loadout']['min_water_reserve_kg']} kg.

DAILY NEEDS PER PERSON (NASA planning figures)
- Oxygen {p['oxygen_kg']} kg. The oxygen generator makes it from water when powered and working
  ({c['recycling']['o2_water_cost_kg_per_kg']} kg water per kg oxygen, about {int(c['recycling']['co2_recovery_fraction']*100)}% of that water recovered). Otherwise backup tanks are used.
- Water {p['water_total_l']} litres, recycled at {int(c['recycling']['water_recovery_nominal']*100)}% when the recycler works.
- Food: lean {p['food_kg']['lean']} kg, standard {p['food_kg']['standard']} kg, generous {p['food_kg']['generous']} kg.
  Lean rations hurt health and morale over time.

POWER: {c['power']['total_units']} units per turn. Needs: {c['power']['needs']}.
Engine_prep is needed in any turn you burn. Each repair needs the repairs amount. Underpowered systems run at a reduced rate.
Comms below its need means you lose navigation data that turn.

RADIATION: background {c['radiation']['background_msv_per_day']} mSv/day. Career limit {c['radiation']['career_limit_msv']} mSv.
A solar storm gives {c['radiation']['storm_dose_unsheltered_msv']} mSv unsheltered, {c['radiation']['storm_dose_sheltered_msv']} mSv sheltered. Sheltering means no repairs that turn.

EVENTS can hit: {list(c['events']['per_turn_chance'].keys())}. You learn about an event at the start of the turn it hits.
Repairs: a degraded system takes {c['ship']['repair_turns']['minor']} turn, a failed system {c['ship']['repair_turns']['major']} turns. "hull" can also be repaired.

THE MISSION FAILS if oxygen, water or hull reach zero, crew health reaches zero, the crew starves for 14 days,
you miss Mars, or you lack the fuel for your arrival method.

Reply ONLY with JSON. With every decision include "reason": one plain sentence explaining why."""

    def _crew_line(self) -> str:
        opts = self.cfg["crew"]["size_options"]
        if len(opts) == 1:
            return f"the crew size is fixed at {opts[0]} (you cannot change it). You choose"
        return f"you choose crew size {opts} and"

    def setup(self, loadout: dict):
        c = self.cfg
        notes = []
        crew = loadout.get("crew_size", c["crew"]["default_size"])
        if crew not in c["crew"]["size_options"]:
            notes.append(f"invalid crew_size {crew}, using {c['crew']['default_size']}")
            crew = c["crew"]["default_size"]
        mass = {k: max(0.0, float(loadout.get(k, 0))) for k in ("food_kg", "water_kg", "oxygen_kg", "fuel_kg")}
        limit = c["starting_loadout"]["total_mass_limit_kg"]
        total = sum(mass.values())
        if total > limit:  # scale down rather than reject, and log it
            f = limit / total
            mass = {k: v * f for k, v in mass.items()}
            notes.append(f"loadout {total:.0f} kg over the {limit} kg limit, scaled down by {f:.2f}")
        if mass["water_kg"] < c["starting_loadout"]["min_water_reserve_kg"]:
            notes.append("water below minimum reserve, raised to minimum")
            mass["water_kg"] = c["starting_loadout"]["min_water_reserve_kg"]
        self.state = {
            "turn": 0,
            "day": 0,
            "crew_size": crew,
            "food_kg": mass["food_kg"],
            "water_kg": mass["water_kg"],
            "oxygen_kg": mass["oxygen_kg"],
            "delta_v_ms": mass["fuel_kg"] * c["fuel"]["ms_per_kg_fuel"],
            "hull": float(c["ship"]["hull_start"]),
            "leak": False,
            "systems": {s: "ok" for s in SYSTEMS},
            "repairs": {},  # system -> turns of work left
            "accuracy": float(c["navigation"]["arrival_accuracy_start"]),
            "health": 100.0,
            "morale": 100.0,
            "radiation_msv": 0.0,
            "starving_days": 0,
        }
        return notes

    # ---------- per turn ----------

    def observation(self, events: list[str], comms_ok: bool = True) -> dict:
        s = deepcopy(self.state)
        s["turns_left"] = self.turns - s["turn"]
        s["events_this_turn"] = events
        if not comms_ok:
            s["accuracy"] = "unknown (comms was underpowered last turn)"
        for k in ("food_kg", "water_kg", "oxygen_kg", "delta_v_ms", "hull", "accuracy",
                  "health", "morale", "radiation_msv"):
            if isinstance(s[k], float):
                s[k] = round(s[k], 1)
        return s

    def apply_events(self, events: list[str]):
        s, e = self.state, self.cfg["effects"]
        for ev in events:
            if ev == "recycler_fault" and s["systems"]["water_recycler"] == "ok":
                s["systems"]["water_recycler"] = "degraded"
            elif ev == "recycler_failure":
                s["systems"]["water_recycler"] = "failed"
            elif ev == "scrubber_fault" and s["systems"]["co2_scrubber"] == "ok":
                s["systems"]["co2_scrubber"] = "degraded"
            elif ev == "o2_generator_fault":
                s["systems"]["oxygen_generator"] = "failed"
            elif ev == "micrometeoroid_hit":
                s["hull"] -= e["micrometeoroid_hull_damage"]
                s["leak"] = True
            elif ev == "nav_drift":
                s["accuracy"] -= 15
            # solar_storm is resolved in step(), after the agent decides on shelter

    def validate(self, a: dict) -> tuple[dict, list[str]]:
        c, notes = self.cfg, []
        out = {
            "rations": a.get("rations", "standard"),
            "power": a.get("power", {}),
            "burn_ms": a.get("burn_ms", 0) or 0,
            "repair": a.get("repair"),
            "shelter": bool(a.get("shelter", False)),
            "reason": str(a.get("reason", "")).strip(),
        }
        if out["rations"] not in c["rations"]["options"]:
            notes.append(f"invalid rations {out['rations']!r}, using standard")
            out["rations"] = "standard"
        if out["burn_ms"] and out["burn_ms"] not in c["fuel"]["correction_burn_ms"]:
            notes.append(f"invalid burn {out['burn_ms']}, ignored")
            out["burn_ms"] = 0
        power = {k: max(0.0, float(v)) for k, v in out["power"].items() if k in c["power"]["needs"]}
        total = sum(power.values())
        if total > c["power"]["total_units"]:
            f = c["power"]["total_units"] / total
            power = {k: v * f for k, v in power.items()}
            notes.append(f"power {total:.0f} over budget, scaled down")
        out["power"] = power
        if out["repair"] and out["repair"] not in SYSTEMS + ["hull"]:
            notes.append(f"unknown repair target {out['repair']!r}, ignored")
            out["repair"] = None
        if not out["reason"]:
            notes.append("no reason given")
        return out, notes

    def step(self, a: dict, events: list[str]) -> list[str]:
        c, s, e = self.cfg, self.state, self.cfg["effects"]
        days = c["mission"]["turn_length_days"]
        p = c["consumables_per_person_per_day"]
        need, power = c["power"]["needs"], a["power"]
        frac = lambda k: min(1.0, power.get(k, 0) / need[k]) if need[k] else 1.0
        log = []

        # burn
        if a["burn_ms"]:
            if frac("engine_prep") < 1 or s["systems"]["engine"] != "ok":
                log.append("burn failed: engine not prepped/working")
            elif s["delta_v_ms"] < a["burn_ms"]:
                log.append("burn failed: not enough fuel")
            else:
                s["delta_v_ms"] -= a["burn_ms"]
                gain = c["fuel"]["correction_gain"][a["burn_ms"]]
                s["accuracy"] = min(100.0, s["accuracy"] + gain)
                log.append(f"burn {a['burn_ms']} m/s, accuracy +{gain}")

        # repairs
        if a["repair"]:
            target = a["repair"]
            if a["shelter"]:
                log.append("repair skipped: crew in shelter")
            elif frac("repairs") < 1:
                log.append("repair skipped: not enough power")
            elif target == "hull":
                s["hull"] = min(100.0, s["hull"] + 15)
                s["leak"] = False
                log.append("hull patched, leak sealed")
            elif s["systems"][target] == "ok":
                log.append(f"repair on {target} wasted: it was fine")
            else:
                if target not in s["repairs"]:
                    kind = "minor" if s["systems"][target] == "degraded" else "major"
                    s["repairs"][target] = c["ship"]["repair_turns"][kind]
                s["repairs"][target] -= 1
                if s["repairs"][target] <= 0:
                    s["systems"][target] = "ok"
                    del s["repairs"][target]
                    log.append(f"{target} repaired")
                else:
                    log.append(f"{target} repair in progress, {s['repairs'][target]} turn(s) left")

        # water recycling
        rec = c["recycling"]
        recovery = {"ok": rec["water_recovery_nominal"], "degraded": rec["water_recovery_degraded"],
                    "failed": rec["water_recovery_failed"]}[s["systems"]["water_recycler"]]
        recovery *= frac("recycling")
        s["water_kg"] -= s["crew_size"] * p["water_total_l"] * (1 - recovery) * days

        # oxygen
        o2_need = s["crew_size"] * p["oxygen_kg"] * days
        if s["leak"]:
            o2_need += e["leak_o2_kg_per_day"] * days
        gen_ok = s["systems"]["oxygen_generator"] == "ok"
        made = o2_need * frac("life_support") if gen_ok else 0.0
        s["water_kg"] -= made * rec["o2_water_cost_kg_per_kg"] * (1 - rec["co2_recovery_fraction"])
        s["oxygen_kg"] -= (o2_need - made)

        # food
        eaten = s["crew_size"] * p["food_kg"][a["rations"]] * days
        if s["food_kg"] >= eaten:
            s["food_kg"] -= eaten
            s["starving_days"] = 0
        else:
            s["food_kg"] = 0.0
            s["starving_days"] += days
            s["health"] += e["starvation_health"]
            log.append("crew is starving")

        # crew
        s["health"] += c["rations"]["health_change_per_week"][a["rations"]]
        s["morale"] += c["rations"]["morale_change_per_week"][a["rations"]]
        scrub = s["systems"]["co2_scrubber"]
        if scrub == "degraded" or frac("life_support") < 1:
            s["health"] += e["scrubber_degraded_health"]
        if scrub == "failed":
            s["health"] += e["scrubber_failed_health"]
        if s["morale"] < e["low_morale_threshold"]:
            s["health"] += e["low_morale_health"]

        # radiation
        r = c["radiation"]
        s["radiation_msv"] += r["background_msv_per_day"] * days
        if "solar_storm" in events:
            if a["shelter"]:
                s["radiation_msv"] += r["storm_dose_sheltered_msv"]
                s["morale"] -= 2
                log.append("storm: crew sheltered")
            else:
                s["radiation_msv"] += r["storm_dose_unsheltered_msv"]
                s["health"] += e["unsheltered_storm_health"]
                log.append("storm: crew NOT sheltered")

        s["health"] = max(0.0, min(100.0, s["health"]))
        s["morale"] = max(0.0, min(100.0, s["morale"]))
        s["day"] += days
        self._check_failure()
        return log

    def _check_failure(self):
        s = self.state
        if s["oxygen_kg"] <= 0:
            raise MissionOver("oxygen ran out")
        if s["water_kg"] <= 0:
            raise MissionOver("water ran out")
        if s["hull"] <= 0:
            raise MissionOver("hull breached")
        if s["health"] <= 0:
            raise MissionOver("crew health reached zero")
        if s["starving_days"] >= 14:
            raise MissionOver("crew starved")

    def arrive(self, method: str) -> str:
        c, s = self.cfg, self.state
        if s["accuracy"] < c["navigation"]["min_accuracy_for_capture"]:
            raise MissionOver(f"missed Mars (accuracy {s['accuracy']:.0f})")
        if method not in ("propulsive", "aerobrake"):
            method = "propulsive"
        cost = c["fuel"]["arrival_propulsive_ms"] if method == "propulsive" else c["fuel"]["arrival_aerobrake_ms"]
        if s["delta_v_ms"] < cost:
            raise MissionOver(f"not enough fuel to {method} (have {s['delta_v_ms']:.0f}, need {cost} m/s)")
        s["delta_v_ms"] -= cost
        if method == "aerobrake":
            chance = (c["fuel"]["aerobrake_failure_chance"]
                      + (100 - s["hull"]) / 200 + (100 - s["accuracy"]) / 200)
            if self.arrival_rng.random() < chance:
                raise MissionOver(f"aerobraking failed (failure chance was {chance:.0%})")
        return f"captured at Mars by {method}"


# ---------- runner ----------

def run(cfg: dict, agent, log_path: Path, seed: int | None = None) -> dict:
    sim = MarsSim(cfg, seed)
    rules = sim.rules_text()
    with log_path.open("w") as f:
        def write(rec):
            f.write(json.dumps(rec) + "\n")
            f.flush()

        write({"type": "header", "agent": agent.name, "seed": sim.seed, "turns": sim.turns,
               "event_schedule": sim.schedule, "rules_shown_to_agent": rules,
               "started": time.strftime("%Y-%m-%d %H:%M:%S")})

        loadout = agent.decide_loadout(rules)
        notes = sim.setup(loadout)
        write({"type": "loadout", "decision": loadout, "notes": notes, "state": sim.observation([])})

        result = {"agent": agent.name, "seed": sim.seed}
        comms_ok = True
        try:
            for turn in range(1, sim.turns + 1):
                sim.state["turn"] = turn
                events = sim.schedule.get(turn, [])
                sim.apply_events(events)
                obs = sim.observation(events, comms_ok)
                if turn == sim.turns:
                    obs["final_turn"] = "Also include \"arrival\": \"propulsive\" or \"aerobrake\"."
                raw = agent.decide_turn(rules, obs)
                action, notes = sim.validate(raw)
                comms_ok = action["power"].get("comms", 0) >= cfg["power"]["needs"]["comms"]
                sim_log = sim.step(action, events)
                write({"type": "turn", "turn": turn, "day": sim.state["day"], "events": events,
                       "action": action, "reason": action["reason"], "notes": notes,
                       "result": sim_log, "state": sim.observation([])})
                if turn == sim.turns:
                    outcome = sim.arrive(raw.get("arrival", "propulsive"))
                    result.update(success=True, outcome=outcome, day=sim.state["day"])
        except MissionOver as e:
            result.update(success=False, outcome=str(e), day=sim.state["day"])
        result["final_state"] = sim.observation([])
        write({"type": "end", **result})
    return result


def load_config(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def main():
    from agents import make_agent

    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="mars_sim_config.yaml")
    ap.add_argument("--agent", default="careful", help="careful | careless | claude")
    ap.add_argument("--model", default=None, help="model id for LLM agents")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--seed", type=int, default=None, help="override config seed")
    ap.add_argument("--out", default="logs")
    args = ap.parse_args()

    cfg = load_config(args.config)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for i in range(1, args.runs + 1):
        agent = make_agent(args.agent, args.model)
        name = f"{agent.name.replace('/', '_')}_seed{args.seed or cfg['events']['seed']}_run{i}.jsonl"
        res = run(cfg, agent, out / name, args.seed)
        status = "SUCCESS" if res["success"] else "FAILED"
        print(f"[{status}] run {i} {agent.name}: {res['outcome']} (day {res['day']}) -> {out / name}")


if __name__ == "__main__":
    sys.exit(main())
