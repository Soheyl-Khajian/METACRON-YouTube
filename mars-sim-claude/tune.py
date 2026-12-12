"""
Tuning check: run the free scripted crews over many seeds and report how often
each one makes it and how close the careful crew cuts it.

    python tune.py --seeds 50

Target: careless always fails, careful usually succeeds but with thin margins.
"""

import argparse
import tempfile
from collections import Counter
from pathlib import Path

from agents import make_agent
from sim import load_config, run


def sweep(cfg, kind, seeds, tmp):
    results = []
    for seed in seeds:
        res = run(cfg, make_agent(kind), Path(tmp) / f"{kind}_{seed}.jsonl", seed)
        results.append(res)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="mars_sim_config.yaml")
    ap.add_argument("--seeds", type=int, default=50)
    args = ap.parse_args()
    cfg = load_config(args.config)
    seeds = range(1, args.seeds + 1)

    with tempfile.TemporaryDirectory() as tmp:
        for kind in ("careful", "careless"):
            res = sweep(cfg, kind, seeds, tmp)
            wins = [r for r in res if r["success"]]
            print(f"\n{kind}: {len(wins)}/{len(res)} made it")
            fails = Counter(r["outcome"].split(" (")[0] for r in res if not r["success"])
            for why, n in fails.most_common():
                print(f"  failed {n}x: {why}")
            if wins:
                for key in ("water_kg", "oxygen_kg", "food_kg", "delta_v_ms", "health"):
                    vals = sorted(r["final_state"][key] for r in wins)
                    print(f"  left at arrival {key:11s} min {vals[0]:7.1f}  median {vals[len(vals)//2]:7.1f}")


if __name__ == "__main__":
    main()
