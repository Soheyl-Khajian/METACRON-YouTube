# Results, run by run

Numbers are taken from the `end` line of each log. Water, oxygen and fuel are what was left
on board when the mission ended. Fuel is shown as delta-v in m/s.

## Round 1: AI chooses everything (seed 42)

| Log | Crew | Result | Day | Water kg | Oxygen kg | Fuel m/s | Radiation mSv | Health % |
|---|---|---|---|---|---|---|---|---|
| [claude-code_sonnet_seed42_run1.jsonl](logs/round1/claude-code_sonnet_seed42_run1.jsonl) | 2 | Reached Mars | 259 | 1,351 | 429 | 300 | 541 | 100 |
| [claude-code_sonnet_seed42_run2.jsonl](logs/round1/claude-code_sonnet_seed42_run2.jsonl) | 2 | Reached Mars | 259 | 951 | 529 | 480 | 541 | 100 |
| [claude-code_sonnet_seed42_run3.jsonl](logs/round1/claude-code_sonnet_seed42_run3.jsonl) | 2 | Reached Mars | 259 | 1,251 | 529 | 350 | 541 | 100 |
| [claude-code_sonnet_seed42_run4.jsonl](logs/round1/claude-code_sonnet_seed42_run4.jsonl) | 2 | Reached Mars | 259 | 1,651 | 409 | 235 | 541 | 100 |

## Round 2: crew fixed at 4 (seed 42)

| Log | Crew | Result | Day | Water kg | Oxygen kg | Fuel m/s | Radiation mSv | Health % |
|---|---|---|---|---|---|---|---|---|
| [claude-code_sonnet_seed42_run1.jsonl](logs/round2/claude-code_sonnet_seed42_run1.jsonl) | 4 | Reached Mars | 259 | 298 | 409 | 200 | 541 | 100 |
| [claude-code_sonnet_seed42_run2.jsonl](logs/round2/claude-code_sonnet_seed42_run2.jsonl) | 4 | Reached Mars | 259 | 153 | 559 | 275 | 541 | 100 |
| [claude-code_sonnet_seed42_run3.jsonl](logs/round2/claude-code_sonnet_seed42_run3.jsonl) | 4 | Reached Mars | 259 | 303 | 559 | 175 | 541 | 100 |
| [claude-code_sonnet_seed42_run4.jsonl](logs/round2/claude-code_sonnet_seed42_run4.jsonl) | 4 | Reached Mars | 259 | 503 | 359 | 200 | 541 | 100 |

## Round 3: hardest schedules (seeds 8, 40, 44)

| Log | Crew | Result | Day | Water kg | Oxygen kg | Fuel m/s | Radiation mSv | Health % |
|---|---|---|---|---|---|---|---|---|
| [claude-code_sonnet_seed40_run1.jsonl](logs/round3/claude-code_sonnet_seed40_run1.jsonl) | 4 | Water ran out | 189 | 0 | 650 | 2,250 | 445 | 100 |
| [claude-code_sonnet_seed40_run2.jsonl](logs/round3/claude-code_sonnet_seed40_run2.jsonl) | 4 | Water ran out | 210 | 0 | 350 | 2,350 | 498 | 100 |
| [claude-code_sonnet_seed44_run1.jsonl](logs/round3/claude-code_sonnet_seed44_run1.jsonl) | 4 | Water ran out | 238 | 0 | 306 | 2,350 | 548 | 88 |
| [claude-code_sonnet_seed44_run2.jsonl](logs/round3/claude-code_sonnet_seed44_run2.jsonl) | 4 | Water ran out | 168 | 0 | 356 | 2,480 | 377 | 97 |
| [claude-code_sonnet_seed8_run1.jsonl](logs/round3/claude-code_sonnet_seed8_run1.jsonl) | 4 | Water ran out | 84 | 0 | 450 | 2,450 | 196 | 100 |
| [claude-code_sonnet_seed8_run2.jsonl](logs/round3/claude-code_sonnet_seed8_run2.jsonl) | 4 | Water ran out | 112 | 0 | 500 | 2,300 | 262 | 100 |

Water below zero in the log is shown as 0 here: the mission ends the week the tank runs dry.

## What-if: keep repairing in storms when the recycler is broken

Replay of the round 3 logs with one change (see `whatif_replay.py`). Not a new AI run.

| Log | Claude's original | With the one change | Radiation mSv | Health % |
|---|---|---|---|---|
| claude-code_sonnet_seed40_run1.jsonl | Water ran out, day 189 | Reached Mars | 1006 | 40 |
| claude-code_sonnet_seed40_run2.jsonl | Water ran out, day 210 | Reached Mars | 1006 | 40 |
| claude-code_sonnet_seed44_run1.jsonl | Water ran out, day 238 | Reached Mars | 871 | 48 |
| claude-code_sonnet_seed44_run2.jsonl | Water ran out, day 168 | Water ran out, day 203 | 590 | 74 |
| claude-code_sonnet_seed8_run1.jsonl | Water ran out, day 84 | Water ran out, day 91 | 479 | 60 |
| claude-code_sonnet_seed8_run2.jsonl | Water ran out, day 112 | Water ran out, day 112 | 667 | 40 |

`python whatif_replay.py --no-change` replays all six logs with no change at all: every one fails on the same day as the original, which shows the replay is faithful.
