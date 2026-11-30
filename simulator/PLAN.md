# Simulator plan

Design reference for the simulator and experiment behind the report: what was built, why, and what remains. The research plan (`research-plan/II2202-research-plan.tex`) is the starting point; every deviation from it is listed below and must be stated in the report. Usage is in `README.md`; results are in `results/main/RESULTS.md`.

## Research questions

- **RQ1 (efficiency):** how do decentralized auction-based, centralized and non-cooperative allocation compare in mission efficiency under nominal conditions? Metrics: mission time `T_mission`, total distance `D_total`, completion rate `R_comp`
- **RQ2 (resilience):** how do they compare under random, targeted and coordinator failures? Metrics: failure cost `C_fail = (T_failure − T_nominal) / T_nominal` and `R_comp`
- **H1:** centralized allocation is fastest under nominal conditions
- **H2:** under failures, decentralized allocation has a lower failure cost and a higher completion rate than the baselines
- Supporting measures, without hypothesis tests: workload balance (coefficient of variation), communication overhead, localization RMSE

## Model

- **Base:** [EmirhanCalik/swarm-drone-sim](https://github.com/EmirhanCalik/swarm-drone-sim) (MIT), pinned to `f15e73d`, unmodified. It provides 2D point-mass dynamics (`dt = 0.08`, maximum speed 2.5) with separation, alignment, cohesion, a seek term and a collision safety layer. Everything else is in this project
- **Scenario:** N ∈ {5, 10, 20} drones from a seeded random swarm; K = 2N stationary targets on a grid 20 units away. Identical initial states for every strategy in a seed
- **Movement:** an active drone seeks its current target; an idle drone holds the point where it became idle. Linear velocity damping, `v ← v·exp(−1.0·dt)`, is added in the adapter because the upstream seek term is an undamped spring that makes drones orbit targets
- **Sensing:** within radius 1.2 a drone gets one observation per step with noise σ = 0.5, seeded by (seed, drone, target, step) so noise is identical across strategies. A task completes when the fused estimate reaches uncertainty 0.1 (25 observations)
- **Communication:** drones within radius `R_c` are linked; messages are instant and lossless. Two counts are recorded: point-to-point messages, and broadcast transmissions (one per sender per round)
- **Task cost** (centralized and decentralized): `distance / max(1 − d_flown / d_max, 0.05)`, with `d_max = 106.7`, twice the longest per-drone pilot distance. Drones never stop for battery

## Strategies

- **Non-cooperative:** targets are split evenly at the start (fewest targets, then distance, then ID); each drone visits its own in nearest-next order. No messages and no recovery
- **Centralized:** every heartbeat (5 steps), drones send position, flown distance and observations to a station that reaches everyone. The station fuses observations and matches idle drones to pending targets (`linear_sum_assignment`, one task each). A drone silent for 15 steps is declared failed and its task reassigned. After station loss, drones fuse their own observations and pursue the nearest target they do not know is complete
- **Decentralized consensus-based auction** (single assignment, CBAA style; Choi, Brunet and How, 2009, to be verified before citing): each drone keeps a table `task → (status, epoch, owner, bid, lease)`. An idle drone claims its cheapest task that is pending or held with a worse bid. Each step, drones send neighbors the entries they are not known to hold, and receivers keep the higher priority `(completed, epoch, −bid, −owner, lease)`. A drone that is outbid drops its task. Owners renew leases each heartbeat. An entry whose lease is 15 steps old is reopened in a new epoch. Observations are shared as source-tagged cumulative summaries, so nothing is double counted. No drone uses information it has not received; a disconnection looks like a failure and is counted as a false re-auction

## Failures

- **Conditions:** nominal; random (one drone, `default_rng([seed, 7])`); targeted (highest degree in the initial graph at radius 8, ties by smallest distance sum, then ID); coordinator (the centralized station; a nominal control for the other strategies)
- **Trigger:** at the start of the step after the trial records ⌈K/3⌉ completions, so every strategy is hit at the same mission progress. The failed drone is the same for all strategies in a seed
- **Recovery latency:** time from the failure until another drone is assigned the failed drone's task or the task completes

## Experiment (frozen in `configs/main.json`)

- 40 seeds (0–39) × N ∈ {5, 10, 20} × 4 conditions × 5 strategy variants (non-cooperative, centralized, decentralized at `R_c` ∈ {2, 4, 8}) = 2,400 trials; run limits 690, 1089 and 1686 steps
- Settings chosen from two pilots (`results/pilot-20261126*`): seek/alignment/cohesion weights 1.0/0.1/0.05, damping 1.0, heartbeat 5 and timeout 15 steps
- Seed count: the pilot power check gave 34 pairs for d = 0.5 (α = 0.05, power 0.8); 40 were used
- Sensitivity (`configs/sensitivity-*.json`): N = 10, seeds 200–209, nominal and targeted, varying σ, sensing radius, timeout and seek weight one at a time

## Analysis

- RQ1: factorial ANOVA (strategy × N) on nominal data; RQ2: strategy × N × failure type on random and targeted data; seed as a block; decentralized at the reference radius 8. The effect of `R_c` is modelled separately within the decentralized strategy
- Mission time, distance and failure cost use only seeds where all compared strategies complete. Non-cooperative missions cannot complete after losing a drone, so under drone failure these metrics compare centralized and decentralized only, and non-cooperative is assessed by `R_comp`
- Residuals are checked (Shapiro-Wilk, Levene); time and distance are log-transformed when needed, otherwise the ARTool aligned-rank ANOVA (R) is used. Significant interactions are followed by Holm-corrected paired tests (t or Wilcoxon) with Cohen's d or rank-biserial effect sizes and 95% intervals. The coordinator condition is compared against nominal separately

## Deviations from the research plan

- The simulator builds on an existing open-source package instead of being written from scratch
- Velocity damping is added to the upstream movement model
- Messages have no loss or latency, and the centralized station reaches every drone regardless of distance
- The decentralized strategy is a consensus-based auction instead of an announce, bid and award protocol, with one task per drone, as in the centralized strategy
- Decentralized fusion exchanges source-tagged observation summaries
- Failures are triggered by mission progress rather than at a fixed time; only one drone fails (see next steps)
- Targeted failure uses initial-graph degree with distance and ID tie-breaks, not workload
- Battery only weights the cost, for both cooperative strategies
- Communication radii are 2, 4 and 8 instead of up to 16, because the swarm is fully connected at 8
- 40 seeds instead of 30, from the power check
- Under drone failure, mission time and failure cost compare only centralized and decentralized
- Numba compiles distance and sensing kernels; Taichi is not used. Continuous delivery from tagged versions is not implemented; every result row records its commit and configuration hash

## Harsher-failure experiment (frozen 2026-11-29, before the main results)

- **Why:** the first experiment favours the centralized strategy, whose station reaches every drone, and fails only one drone. This experiment tests the conditions in which H2 expects decentralization to help, without changing the frozen settings
- **New factors:** the centralized station sits at the launch point (−10, 0) with range unlimited, 25, 20 or 15 (out-of-range drones keep their task, then work alone; the station falsely declares them failed and readmits them). A `multiple` condition fails 20% or 40% of the swarm (rounded up), drawn at random, at milestones spread from a sixth to two thirds of the targets
- **Design (`configs/main-harsh.json`):** seeds 0–39, N ∈ {5, 10, 20}, conditions nominal, random, targeted, coordinator and multiple (0.2, 0.4); decentralized `R_c` ∈ {2, 4, 8}; 5,760 trials. Pilot: `results/pilot-harsh-20261129/`. Default settings reproduce the main batch exactly
- **Planned analyses** (ARTool aligned-rank ANOVA with seed as a random effect; Holm-corrected paired t or Wilcoxon tests with effect sizes; decentralized at `R_c = 8`):
  - A, station range (nominal `T_mission`): variant (centralized at four ranges, decentralized) × N; then each centralized range against decentralized within each N
  - B, number of failures (`C_fail`, unlimited station): strategy (centralized, decentralized) × N × failures (one random drone, 20%, 40%); then centralized against decentralized within each cell. Non-cooperative completion is reported descriptively
  - C, failures with a limited station (`T_mission` under 40% failures): each centralized range against decentralized within each N
  - D, coordinator loss: centralized coordinator against nominal at each range and N
- Results go to `results/main-harsh/`, whatever their direction; the report states which hypotheses they support

## Status and next steps

- Done: the simulator and tests (`uv run check`), the main and sensitivity batches, the analysis, report figures with confidence intervals (`results/report-figures/`), and showcase videos
- **Harsher failures:** piloted and frozen (section above); run the main batch, analyze it as planned, then update the report and slides
- **200-drone runs for the presentation:** the decentralized message exchange takes about 4 s per step at N = 200; profile and optimize it before deciding on external compute
- **Seminar demonstration video:** `results/showcase-harsh/comparison-multiple40-n20-seed0-station20.mp4` (20 drones, 40% failing, station range 20); regenerate with the command in that folder's README
- Optional: review recorded replays together
