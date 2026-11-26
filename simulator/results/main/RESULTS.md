# Main batch results (2026-11-26)

Summary of the evidence for RQ1 and RQ2. All numbers come from `trials.csv` and `analysis/` in this directory. Means are given with 95% confidence half-widths over 40 seeds. Times are in simulated seconds.

## Provenance and checks

- Configuration `configs/main.json`: 40 seeds (0–39); N ∈ {5, 10, 20}; non-cooperative, centralized and decentralized strategies, decentralized at `R_c` ∈ {2, 4, 8}; nominal, random, targeted and coordinator conditions. 2,400 trials
- Code: clean commit `e79c73e` for every row, unique configuration hashes; 26 min 49 s on one core
- Settings: damping 1.0, `d_max = 106.7`, sensing radius 1.2, σ = 0.5, u* = 0.1, heartbeat 5 steps, timeout 15 steps; failures injected after one third of the tasks
- No collisions; minimum pairwise separation 0.91
- All 1,200 random and targeted failures and all 120 centralized coordinator failures were injected; no matched seed was excluded in any cell
- Most models failed the parametric residual checks and were analyzed with the ARTool aligned-rank ANOVA (R 4.3.3, ARTool 0.11.2), with seed as a random effect (`analysis/models/status.json`)

## RQ1: efficiency under nominal conditions

Mission time (s):

| N | Non-cooperative | Centralized | Decentralized `R_c` 2 | 4 | 8 |
|---|---|---|---|---|---|
| 5 | 17.57 ± 0.32 | 13.79 ± 0.33 | 14.45 ± 0.23 | 12.91 ± 0.20 | 12.91 ± 0.19 |
| 10 | 24.50 ± 0.89 | 13.45 ± 0.24 | 14.90 ± 0.21 | 14.06 ± 0.17 | 14.06 ± 0.17 |
| 20 | 37.93 ± 2.25 | 15.81 ± 0.72 | 15.45 ± 0.17 | 14.68 ± 0.23 | 14.62 ± 0.19 |

- Strategy, swarm size and their interaction are all significant (ARTool, strategy × N: F(4, 312) = 343, p < 10⁻¹⁰⁰, partial η² = 0.81)
- Non-cooperative allocation is slowest at every size, and its disadvantage grows with N
- Centralized against decentralized (`R_c = 8`), Holm-corrected paired tests: decentralized is faster at N = 5 (d = 0.79, p = 1.3 × 10⁻⁵) and N = 20 (rank-biserial 0.47, p = 0.009); centralized is faster at N = 10 (d = −0.55, p = 0.001). **H1 (centralized fastest) is supported only at N = 10**
- Total distance follows the same pattern (N = 20: centralized 539, decentralized 512, non-cooperative 833 units)
- Workload is much less even under decentralized allocation (coefficient of variation 0.7–1.2) than centralized (0.06–0.13), because nearby drones claim adjacent targets in sequence

## RQ2: resilience to failures

Failure cost under drone failure (% increase in mission time over the paired nominal run):

| Condition | N | Centralized | Decentralized `R_c` 2 | 4 | 8 |
|---|---|---|---|---|---|
| Random | 5 | 5.5 ± 2.7 | 4.2 ± 1.6 | 7.2 ± 1.5 | 7.3 ± 1.5 |
| Random | 10 | 0.7 ± 2.4 | 5.3 ± 2.1 | 2.8 ± 2.0 | 2.9 ± 1.9 |
| Random | 20 | −2.3 ± 3.3 | 1.0 ± 1.2 | 1.4 ± 1.7 | 1.3 ± 2.0 |
| Targeted | 5 | 4.2 ± 2.7 | 5.6 ± 1.8 | 4.9 ± 1.4 | 5.0 ± 1.4 |
| Targeted | 10 | 1.5 ± 2.3 | 4.2 ± 1.7 | 3.1 ± 2.1 | 2.3 ± 2.3 |
| Targeted | 20 | −0.7 ± 4.0 | 1.9 ± 1.2 | 3.3 ± 2.2 | 3.2 ± 1.6 |

- Losing one drone after a third of the mission costs at most about 7%, and the cost shrinks with swarm size
- Strategy has a small but significant main effect on failure cost (centralized against decentralized at `R_c = 8`; ARTool F(1, 429) = 10.9, p = 0.001, partial η² = 0.025). The mean cost is 1.5% for centralized and 3.7% for decentralized. Random and targeted failures do not differ (p = 0.75), and no interaction with strategy is significant. **H2's lower-failure-cost part is not supported in this scenario**
- Completion rate: centralized and decentralized complete every mission under failure; non-cooperative completes 86–97% of targets, because the failed drone's targets are never reassigned. **H2's higher-completion part is supported against non-cooperative, but not against centralized**
- Coordinator loss is where decentralization pays off: centralized missions slow down by 7%, 30% and 33% at N = 5, 10 and 20 (14.81, 17.52 and 21.10 s against 13.79, 13.45 and 15.81 s nominal; Holm-corrected p ≤ 0.008), while the decentralized strategy has no coordinator to lose
- Recovery, the time until the failed drone's task is assigned to another drone or completed: centralized 1.11–1.34 s, since the station must first detect the silence (detection 1.12 s); decentralized at `R_c = 8` 0.68–1.34 s, faster in larger swarms

## Supporting measures

- **Communication** (MB per mission, nominal; point-to-point / broadcast): centralized 0.06, 0.12 and 0.27 at N = 5, 10 and 20. Decentralized at `R_c = 8`: 0.68/0.18, 5.45/0.66 and 35.2/2.68. Decentralized point-to-point traffic grows roughly with the square of N, because lease renewals are forwarded over every link. Counted as broadcasts, it grows roughly linearly. Within the decentralized strategy, range and N interact strongly (ARTool range × N: F(4, 312) = 7,144)
- **Communication range:** `R_c = 2` disconnects the swarm, producing false re-auctions of live drones (14–79 per mission), duplicate claims and about 1 s longer missions, but less traffic. `R_c = 4` and `8` give nearly identical mission times and failure costs; failure cost does not depend on range (p = 0.75)
- **Localization error and workload:** see `analysis/descriptive.csv` and `analysis/figures/workload.png`

## Sensitivity (appendix)

Nine batches at N = 10 with seeds 200–209, nominal and targeted failure, each changing one parameter from the frozen settings (`../sensitivity/`, figure `../report-figures/sensitivity`). Mission times (s, nominal) and failure costs (%, targeted) for centralized and decentralized (`R_c = 8`):

| Variant | Centralized time | Decentralized time | Centralized cost | Decentralized cost |
|---|---|---|---|---|
| Baseline | 13.24 ± 0.48 | 14.10 ± 0.38 | 7.2 ± 9.2 | 0.0 ± 3.1 |
| Seek weight 0.75 | 13.96 ± 0.58 | 14.37 ± 0.32 | 1.3 ± 4.6 | −0.6 ± 3.5 |
| Seek weight 1.25 | 13.64 ± 1.25 | 14.02 ± 0.28 | 3.4 ± 5.0 | 1.2 ± 3.8 |
| Sensing radius 1.0 | 15.04 ± 0.64 | 17.30 ± 1.20 | −1.6 ± 5.5 | −4.4 ± 5.7 |
| Sensing radius 1.4 | 12.72 ± 0.58 | 12.94 ± 0.27 | 1.2 ± 5.1 | 0.5 ± 2.1 |
| σ = 0.4 | 11.64 ± 0.28 | 12.68 ± 0.36 | 2.3 ± 4.1 | −1.8 ± 3.3 |
| σ = 0.6 | 15.72 ± 1.21 | 16.72 ± 0.45 | 9.4 ± 8.3 | 1.1 ± 3.6 |
| Timeout 10 steps | 13.24 ± 0.48 | 14.10 ± 0.38 | 7.8 ± 8.1 | 0.0 ± 3.1 |
| Timeout 25 steps | 13.24 ± 0.48 | 14.10 ± 0.38 | 4.2 ± 7.0 | 0.0 ± 3.1 |

- The ordering of the strategies at N = 10 is the same in every variant: centralized is slightly faster than decentralized, and non-cooperative is much slower (23.5–27.8 s)
- Mission times shift as expected with the sensing parameters: a smaller sensing radius or noisier sensing (σ = 0.6) needs longer dwell, and the decentralized strategy is hit harder by a sensing radius of 1.0 (17.3 against 15.0 s)
- Failure costs remain small in every variant, and their intervals include zero in most cells; no variant changes the RQ2 conclusion
- The timeout does not change decentralized results at all, because survivors take over a failed drone's task by outbidding before its lease expires. Nominal results are unaffected by the timeout for both strategies
- Non-cooperative completion under targeted failure stays at 92.5–94% in every variant; centralized and decentralized always complete

## Points to keep in mind for the report

- The arena is small and failures are mild (one drone, after one third of the tasks), so failure costs are a few percent. Differences between centralized and decentralized are statistically detectable but small in absolute terms (about 1 s)
- Centralized drones are idle between heartbeats (the station plans every 0.4 s), which explains part of the decentralized advantage at N = 5 and N = 20
- Report figures with 95% confidence intervals are in `../report-figures/`
- Harsher failures are planned for the final report (see `../../PLAN.md`); the draft should say so
