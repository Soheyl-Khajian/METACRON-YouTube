"""
What-if replay for round 3 (the end of the video).

Question: Claude sheltered from every solar storm, even when the water recycler was broken.
What happens if, in exactly those turns, the crew skips the shelter and keeps repairing instead?

How it works:
  * Same sim, same rules (mars_sim_config_round2.yaml), same event schedule (seed).
  * Every turn replays Claude's own logged decision, unchanged, with one exception:
    in a storm turn where the water recycler is not working, the crew does NOT shelter,
    repairs the recycler instead (power for repairs is switched on if Claude had it off;
    everything else in Claude's power plan stays as it was), and takes the full storm dose.
  * If the replayed ship lives longer than Claude's original run, the remaining turns are
    flown by the scripted CarefulAgent (agents.py) with the same one exception.
  * No model is called. Anyone can run it for free:
        python whatif_replay.py              # the what-if
        python whatif_replay.py --no-change  # faithfulness check: replays Claude's runs
                                             # unchanged, every run must fail on the same day
"""

import argparse
import json
from pathlib import Path

from agents import CarefulAgent
from sim import MarsSim, MissionOver, load_config

CONFIG = "mars_sim_config_round2.yaml"
LOGS = sorted(Path("logs/round3").glob("*.jsonl"))


def keep_repairing(action: dict, sim: MarsSim, events: list[str]) -> dict:
    """The single change: in a storm with the recycler down, repair instead of sheltering."""
    if "solar_storm" in events and sim.state["systems"]["water_recycler"] != "ok":
        action = dict(action)
        power = dict(action.get("power", {}))
        power["repairs"] = max(power.get("repairs", 0), 10)
        action.update(shelter=False, repair="water_recycler", power=power)
    return action


def replay(log_path: Path, cfg: dict, change: bool = True) -> dict:
    lines = [json.loads(l) for l in log_path.open()]
    header = lines[0]
    loadout = next(l for l in lines if l["type"] == "loadout")["decision"]
    claude_turns = {l["turn"]: l["action"] for l in lines if l["type"] == "turn"}

    sim = MarsSim(cfg, header["seed"])
    assert sim.schedule == {int(k): v for k, v in header["event_schedule"].items()}, "schedule mismatch"
    sim.setup(loadout)
    fallback = CarefulAgent()
    weeks = []
    original_end = lines[-1]
    result = {"log": log_path.name, "seed": header["seed"],
              "claude_original": {"outcome": original_end["outcome"], "day": original_end["day"]}}
    try:
        for turn in range(1, sim.turns + 1):
            sim.state["turn"] = turn
            events = sim.schedule.get(turn, [])
            sim.apply_events(events)
            if turn in claude_turns:
                raw, who = claude_turns[turn], "claude"
            else:
                raw, who = fallback.decide_turn("", sim.observation(events)), "careful"
            if change:
                raw = keep_repairing(raw, sim, events)
            action, _ = sim.validate(raw)
            sim.step(action, events)
            s = sim.observation([])
            weeks.append({"turn": turn, "by": who, "water_kg": round(s["water_kg"]),
                          "radiation_msv": round(s["radiation_msv"]), "health": round(s["health"])})
            if turn == sim.turns:
                result.update(success=True, outcome=sim.arrive("propulsive"), day=sim.state["day"])
    except MissionOver as e:
        result.update(success=False, outcome=str(e), day=sim.state["day"])
    result["final_radiation_msv"] = round(sim.state["radiation_msv"])
    result["final_health"] = round(sim.state["health"])
    result["weeks"] = weeks
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-change", action="store_true", help="replay Claude's decisions unchanged")
    args = ap.parse_args()
    cfg = load_config(CONFIG)
    results = [replay(p, cfg, change=not args.no_change) for p in LOGS]
    if args.no_change:
        for r in results:
            o = r["claude_original"]
            same = (r["outcome"], r["day"]) == (o["outcome"], o["day"])
            print(f"[{'SAME' if same else 'DIFFERENT'}] {r['log']}: replay {r['outcome']} day {r['day']}, "
                  f"original {o['outcome']} day {o['day']}")
        return
    Path("logs/whatif").mkdir(parents=True, exist_ok=True)
    Path("logs/whatif/whatif_results.json").write_text(json.dumps(results, indent=1))
    for r in results:
        tag = "REACHES MARS" if r["success"] else "FAILED"
        print(f"[{tag}] {r['log']}: {r['outcome']} (day {r['day']}), "
              f"radiation {r['final_radiation_msv']} mSv, health {r['final_health']}%")
    print(f"\n{sum(r['success'] for r in results)}/{len(results)} reach Mars. Results in logs/whatif/whatif_results.json")


if __name__ == "__main__":
    main()
