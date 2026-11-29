# Harsher-failure pilot (2026-11-29)

Calibration pilot for the harsher-failure experiment; not evidence for the report. Clean commit `7091b9a`; `configs/pilot-harsh.json`: seeds 100–104, N ∈ {10, 20}, all strategies, decentralized `R_c` ∈ {4, 8}, centralized station range ∈ {unlimited, 15, 20, 25} around the launch point (−10, 0), and the nominal, random, coordinator and multiple (10% and 30% of the swarm) conditions. 350 trials, 73 s on 4 cores. No collisions.

- Multiple failures alone barely affect the unlimited-range centralized strategy: failure cost 2–3% with 30% of the drones failing, against 6–10% for the decentralized auction
- A range-limited station slows the centralized strategy even without failures. Nominal mission time at N = 10 and 20: unlimited 14.2 and 15.0 s, range 25 14.1 and 16.1 s, range 20 21.8 and 23.0 s, range 15 26.6 and 35.7 s; the decentralized auction takes 13.9 and 14.5 s. Out-of-range drones are falsely declared failed (up to 10 times per mission)
- With a range of 15, the station reaches almost none of the target field, so losing it changes little
- 10% of 10 drones is one drone, which duplicates the random condition; the main batch uses 20% and 40%
- Non-cooperative completion falls to 84–86% with 30% of the drones failing

Decisions for `configs/main-harsh.json`: keep all four station ranges as a factor, so the result is reported across ranges rather than at a chosen one; failure fractions 0.2 and 0.4; the main-batch run limits are long enough (the slowest pilot mission took 39 s at N = 20, against a limit of 135 s).
