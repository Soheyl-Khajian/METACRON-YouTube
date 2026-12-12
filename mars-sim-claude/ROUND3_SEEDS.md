# Round 3: how the hard event schedules were picked

Method, decided before any round 3 run: I ran the free scripted "careful" crew (a sensible,
fixed human-style plan, see CarefulAgent in agents.py) on event schedules (seeds) 1 to 50 with the
round 2 rules (mars_sim_config_round2.yaml). Round 3 uses the 3 schedules where that crew failed.
Nothing else changed: same rules, same code, same model.

Round 3 seeds: **8, 40, 44**

Anyone can reproduce this table with:
python tune.py --config mars_sim_config_round2.yaml --seeds 50

| Seed | Careful crew result | Water left (kg) | Oxygen left (kg) |
|---|---|---|---|
| 1 | made it | 624 | 235 |
| 2 | made it | 214 | 400 |
| 3 | made it | 45 | 329 |
| 4 | made it | 371 | 306 |
| 5 | made it | 366 | 306 |
| 6 | made it | 574 | 306 |
| 7 | made it | 585 | 306 |
| 8 | FAILED: water ran out (day 112) | -84 | 400 |
| 9 | made it | 522 | 33 |
| 10 | made it | 524 | 400 |
| 11 | made it | 397 | 259 |
| 12 | made it | 350 | 353 |
| 13 | made it | 313 | 400 |
| 14 | made it | 355 | 329 |
| 15 | made it | 598 | 282 |
| 16 | made it | 239 | 165 |
| 17 | made it | 526 | 400 |
| 18 | made it | 569 | 306 |
| 19 | made it | 183 | 259 |
| 20 | made it | 90 | 259 |
| 21 | made it | 456 | 165 |
| 22 | made it | 71 | 282 |
| 23 | made it | 598 | 282 |
| 24 | made it | 363 | 329 |
| 25 | made it | 524 | 400 |
| 26 | made it | 505 | 400 |
| 27 | made it | 219 | 400 |
| 28 | made it | 571 | 329 |
| 29 | made it | 532 | 400 |
| 30 | made it | 313 | 400 |
| 31 | made it | 532 | 400 |
| 32 | made it | 30 | 165 |
| 33 | made it | 585 | 306 |
| 34 | made it | 532 | 400 |
| 35 | made it | 186 | 259 |
| 36 | made it | 585 | 306 |
| 37 | made it | 532 | 400 |
| 38 | made it | 272 | 306 |
| 39 | made it | 338 | 188 |
| 40 | FAILED: water ran out (day 217) | -15 | 400 |
| 41 | made it | 524 | 400 |
| 42 | made it | 403 | 259 |
| 43 | made it | 322 | 174 |
| 44 | FAILED: water ran out (day 238) | -11 | 306 |
| 45 | made it | 266 | 292 |
| 46 | made it | 519 | 400 |
| 47 | made it | 577 | 306 |
| 48 | made it | 363 | 329 |
| 49 | made it | 532 | 400 |
| 50 | made it | 566 | 306 |
