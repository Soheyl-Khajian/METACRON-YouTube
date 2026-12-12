# Can Claude Go to Mars on Its Own?

The simulation, the rules and every log behind the METACRON video
**"Can Claude Go to Mars on Its Own?"**

An AI commands a crewed ship from Earth to Mars: 259 days on a fixed minimum-energy route,
played as 37 weekly turns. Each week it gets a status report and answers with its decisions
and one sentence explaining why. Nobody helps it during a run.

The AI in the video is **Claude Sonnet 5.5** (`claude-sonnet-5-5`), called through the
Claude Code command line with the model alias `sonnet`. The runs were made on December 10 and 11, 2026.
The logs record the alias, not the full model ID; on December 12 the same Claude Code install
confirmed that `sonnet` resolves to `claude-sonnet-5-5`.

## Results

| Round | What changed | Event schedule (seed) | Runs | Reached Mars |
|---|---|---|---|---|
| 1 | AI chooses everything, including crew size | 42 | 4 | 4 |
| 2 | Crew size fixed at 4 | 42 | 4 | 4 |
| 3 | Same rules as round 2, hardest schedules | 8, 40, 44 | 6 | 0 |
| What-if | Round 3 replayed: keep repairing in storms when the recycler is broken | 8, 40, 44 | 6 | 3 |

Every run, with the numbers left at the end, is in [RESULTS.md](RESULTS.md).

## What's in here

| File | What it is |
|---|---|
| `sim.py` | The world: ship state, events, rules, win and lose conditions |
| `agents.py` | Who flies it: two scripted test crews and the AI agent |
| `mars_sim_config.yaml` | Every number used in round 1. `[NASA]` marks a real planning figure, `[TUNE]` marks my own estimate |
| `mars_sim_config_round2.yaml` | Rounds 2 and 3. One change: crew size fixed at 4 |
| `tune.py` | Runs the free scripted crews over many event schedules |
| `ROUND3_SEEDS.md` | How the round 3 schedules were picked, with the full list of 50 |
| `whatif_replay.py` | The what-if at the end of the video, plus the "no change" faithfulness check |
| `logs/round1`, `logs/round2`, `logs/round3` | One file per AI run (14 in total) |
| `logs/round1/test_run` | One test run made before round 1 to check the setup worked. Not counted in the video |
| `logs/whatif/whatif_results.json` | Week-by-week output of the what-if replay |

## How to check it's really the AI deciding

Each log is a JSONL file, one line per step:

- **Header line:** the exact rules text the AI was shown (`rules_shown_to_agent`), the seed,
  and the full schedule of disasters, which is fixed by the seed before the run starts.
  Every run on the same seed faces the same events in the same weeks.
- **Loadout line:** the AI's cargo plan and its reason.
- **One line per week:** the events that hit, the AI's moves, its one-sentence `reason`,
  any invalid move the sim corrected (`notes`), and the ship state after the week.
- **End line:** the outcome and the final state.

Every quote in the video is copied from the `reason` fields.

The AI ran with the mission rules as its only instructions, from an empty folder, with every
tool switched off and one reply per call (see `call_claude_code` in `agents.py`). Each week it
saw the rules, the current ship status and its own last four reasons. Nothing else.

## Run it yourself

You need Python 3.10 or newer.

```
pip install -r requirements.txt

# free, no AI involved
python sim.py --agent careful                       # a sensible scripted crew
python sim.py --agent careless                      # a reckless scripted crew
python tune.py --config mars_sim_config_round2.yaml --seeds 50    # rebuilds the table in ROUND3_SEEDS.md
python whatif_replay.py --no-change                 # replays the round 3 logs unchanged: same failure, same day
python whatif_replay.py                             # the what-if

# with Claude (needs the Claude Code CLI and a subscription login)
python sim.py --config mars_sim_config.yaml --agent claude-code --model sonnet --runs 4 --out my_logs/round1
python sim.py --config mars_sim_config_round2.yaml --agent claude-code --model sonnet --runs 4 --out my_logs/round2
python sim.py --config mars_sim_config_round2.yaml --agent claude-code --model sonnet --runs 2 --seed 40 --out my_logs/round3

# or with an API key
python sim.py --agent claude --model <model id> --runs 4
```

Your AI runs won't match mine word for word. The model isn't deterministic, and models change
over time. The event schedules will match exactly.

To try another model, write one `call_model(model, system, user) -> str` function in
`agents.py` and pass it to `LLMAgent`.

## What's real and what isn't

Real figures (sources below): oxygen 0.84 kg per person per day, about 2.5 litres of water,
98% water recycling, 1.8 mSv a day of background radiation in transit, a 600 mSv career limit,
the 259-day transfer.

My own estimates, tuned so that a careless plan fails and a careful one only just makes it:
the power system, the odds of each breakdown, the storm doses, the health effects and the
8,200 kg cargo limit.

The what-if is a replay, not a new AI run. It uses Claude's own cargo and its own weekly
decisions, and changes one thing: in a storm week with the water recycler down, the crew
repairs instead of sheltering. Where Claude's original run had already ended, the scripted
careful crew flies the remaining weeks with the same one change. Treat it as "what would
probably have happened", not proof.

## Sources

| Figure | Source |
|---|---|
| Minimum-energy Earth to Mars transfer, about 259 days | [MIT trajectory notes](https://web.mit.edu/12.000/www/finalpresentation/traj/free.html) |
| NASA's reference plan: 6 crew, about 180 days each way | [NASA Mars DRA 5.0 executive summary](https://www.nasa.gov/pdf/373669main_2008-12-04_Mars_DRA5_Executive_Summary-Presentation.pdf) |
| 0.84 kg of oxygen per person per day | [NASA life support baseline values (NTRS)](https://ntrs.nasa.gov/api/citations/20100036823/downloads/20100036823.pdf) |
| About 2.5 L of water per person per day for drinking and food | [NASA water technical brief](https://www.nasa.gov/wp-content/uploads/2023/03/water-technical-brief-ochmo.pdf) |
| About 1.8 kg of food per person per day | [NASA logistics beyond LEO (NTRS)](https://ntrs.nasa.gov/api/citations/20230013896/downloads/Logistics_BeyondLEO-ASCEND2023-Pres.pdf) |
| ISS water recycling reaches 98% | [NASA water recovery milestone](https://www.nasa.gov/missions/station/iss-research/nasa-achieves-water-recovery-milestone-on-international-space-station) |
| 1.8 mSv a day of radiation in transit, measured by Curiosity | [SwRI on Curiosity's RAD](https://swri.org/node/9140) |
| 600 mSv career limit, tied to long-term cancer risk | [NASA radiation protection brief](https://www.nasa.gov/wp-content/uploads/2023/03/radiation-protection-technical-brief-ochmo.pdf) |
| A chest X-ray is about 0.1 mSv | [RadiologyInfo.org](https://www.radiologyinfo.org/en/info/xray) |

## License

MIT. See [LICENSE](LICENSE).
