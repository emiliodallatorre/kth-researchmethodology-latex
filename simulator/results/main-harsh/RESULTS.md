# Harsher-failure batch results (2026-11-29)

Evidence on when decentralized allocation pays off, following the analysis fixed in `../../PLAN.md` before the results were seen. All numbers come from `trials.csv` and `analysis/` in this directory. Means over 40 seeds; times in simulated seconds; decentralized at `R_c = 8` unless stated.

## Provenance and checks

- Configuration `configs/main-harsh.json`: seeds 0–39; N ∈ {5, 10, 20}; conditions nominal, random, targeted, coordinator, and multiple (20% and 40% of the swarm, rounded up); centralized station range unlimited, 25, 20 or 15 units around the launch point (−10, 0); decentralized `R_c` ∈ {2, 4, 8}. 5,760 trials
- Code: clean commit `5087bc9` for every row; 11 min 46 s on 4 cores. No collisions; every scheduled drone and coordinator failure was injected (`analysis/status.json`)
- The unlimited-range rows reproduce the first main batch exactly
- 20% of 5 drones is one drone, so at N = 5 the 20% condition repeats the random condition
- All centralized and decentralized missions complete in every condition. Analyses: ARTool aligned-rank ANOVA with seed as a random effect, then Holm-corrected paired tests

## A: a station with limited range (nominal)

Mission time (s), `analysis/a_station_range_comparisons.csv` and figure `analysis/figures/harsh_station_range`:

| N | Centralized, unlimited | 25 | 20 | 15 | Decentralized |
|---|---|---|---|---|---|
| 5 | 13.79 | 13.79 | 16.02 | 19.18 | 12.91 |
| 10 | 13.45 | 13.62 | 18.51 | 24.07 | 14.06 |
| 20 | 15.81 | 15.11 | 25.74 | 33.48 | 14.62 |

- Variant, N and their interaction are significant (variant × N: F(8, 546) = 65.2, p < 10⁻⁷⁰, partial η² = 0.49)
- With a range of 25, which covers most of the target field, the centralized strategy performs as with an unlimited station: decentralized is faster at N = 5 (p < 0.001), and the difference is not significant at N = 10 and 20
- With a range of 20 or 15, the decentralized auction is faster at every size (Holm-corrected p < 10⁻⁶; d = 1.45 to 2.95, or r = 1): at range 20 by 3.1, 4.4 and 11.1 s for N = 5, 10 and 20. The gap grows with the swarm
- Out-of-range drones are falsely declared failed by the station (0.9 to 8 times per mission at range 20)

## B: several drone failures (unlimited station)

Failure cost (%), `analysis/b_failures_comparisons.csv` and figure `analysis/figures/harsh_failures`:

| N | Failed drones | Centralized | Decentralized |
|---|---|---|---|
| 5 | 1 / 1 / 2 | 5.5 / 5.5 / 11.2 | 7.3 / 7.3 / 14.6 |
| 10 | 1 / 2 / 4 | 0.7 / 9.2 / 11.9 | 2.9 / 6.9 / 11.2 |
| 20 | 1 / 4 / 8 | −2.3 / −1.9 / 1.1 | 1.3 / 5.3 / 11.7 |

- More failures cost more time for both strategies (failures: F(2, 663) = 54.4, p < 10⁻²⁰, partial η² = 0.14), and the strategy does not change this trend (strategy × failures: p = 0.57)
- The centralized strategy has a small advantage (strategy: F(1, 663) = 20.4, p < 10⁻⁵, partial η² = 0.03) that depends on size (strategy × N: p = 0.001). Only one cell differs after Holm correction: N = 20 with 40% failures, where centralized loses 1.1% and decentralized 11.7% (d = −0.63, p = 0.003)
- Both cooperative strategies still complete every mission. Non-cooperative completion falls to 81–87% (N = 5), 81–89% (N = 10) and 78–89% (N = 20)
- **Several drone failures alone do not favour decentralization when the station reaches every drone**

## C: heavy failures with a limited station

Mission time (s) with 40% of the drones failing, `analysis/c_heavy_failures_comparisons.csv`:

| N | Centralized, unlimited | 25 | 20 | 15 | Decentralized |
|---|---|---|---|---|---|
| 5 | 15.25 | 15.26 | 19.44 | 23.80 | 14.77 |
| 10 | 15.01 | 15.12 | 22.06 | 31.73 | 15.61 |
| 20 | 15.71 | 17.82 | 28.89 | 39.09 | 16.30 |

- Against a station with range 20 or 15, the decentralized auction is faster at every size (Holm-corrected p < 10⁻⁶), by 4.7 to 22.8 s
- Against an unlimited station, centralized is slightly faster at N = 10 and 20 (by about 0.6 s, Holm-corrected p ≤ 0.022); against a range-25 station, only at N = 10 (0.5 s, p = 0.028). The other differences are not significant

## D: coordinator loss at each station range

`analysis/d_coordinator_comparisons.csv`:

- Losing the station slows unlimited and range-25 centralized missions by 7–40% (Holm-corrected p ≤ 0.009 at every size)
- At range 20 or 15 the loss adds little (no significant difference), because the station already reaches few of the busy drones

## Points to keep in mind for the report

- The decentralized auction gives nearly the same mission time in every condition (12.9–16.3 s across sizes, failures and coordinator loss), while the centralized strategy ranges from 13.5 to 39.1 s depending on how well its station reaches the drones
- The result answers RQ2 more precisely: decentralization pays off when coordination itself is limited (station range or station loss), not when individual drones fail
- The station range is a modelling choice; the report should present all four ranges rather than one, as here
- The station sits at the launch point, and drones within range reach it directly without relaying through other drones. Relaying would extend its reach, so these results describe a station without relaying
