# Pilot after the simulator fixes (2026-11-26)

Provisional pilot for review. These settings are not frozen, and the results are not evidence for the report.

## Provenance

- Code: clean commit `f4d1af5bf55525f2f9732d6d83b0edf61f0879ed` (`code_dirty = false` in every row)
- `failure/`: `configs/pilot-failure.example.json`. Seeds 100–104; N ∈ {5, 10, 20}; all strategies; decentralized `R_c` ∈ {4, 8, 16}; nominal, random, targeted and coordinator conditions; progress-triggered failures; damping 1.0; battery disabled (`d_max = null`); sensing radius 1.2; movement weights 1.0/0.1/0.05. 300 trials in 4 min 52 s on two vCPUs
- `timing/`: run-limit and `d_max` candidates from the nominal trials of `failure/`
- `nominal-dmax/`: the nominal grid rerun with the candidate `d_max = 106.7` (`nominal-dmax.json`), 75 trials
- `analysis/`: `drone_swarm_sim.analysis.summary --power-check --inferential` on `failure/`

Event logs and trajectories were not recorded.

## Checks

- Every one of the 300 trials ran without collisions. The minimum pairwise separation was 0.97
- All nominal and coordinator missions completed. All centralized and decentralized missions under random and targeted failure completed. Non-cooperative missions under failure did not complete (completion rate 0.82–0.98), because the failed drone's targets are never reassigned. This is by design
- All 165 applicable failures were injected. In the coordinator condition, the 60 non-centralized trials are nominal controls
- Strategies reached one third of their tasks at similar times (8.0–9.6 s), except non-cooperative (11.3–16.3 s)
- There were no false re-auctions. Duplicate claims occurred mainly at `R_c = 4` and N=20 (about 9–11 steps per mission)

## Provisional results (means over 5 seeds)

Nominal mission time (s):

| N | Non-cooperative | Centralized | Decentralized `R_c` 4 / 8 / 16 |
|---|---|---|---|
| 5 | 17.8 | 13.8 | 12.7 / 12.7 / 12.7 |
| 10 | 25.1 | 14.2 | 13.9 / 13.9 / 13.9 |
| 20 | 32.5 | 15.0 | 14.7 / 14.1 / 14.1 |

- Failure costs are small: random and targeted failures add about 0–1.5 s for centralized and decentralized
- Recovery, the time until the failed drone's task is assigned to another drone or completed, was 1.2–1.6 s for centralized, which first has to detect the silence. For decentralized it was 0.3–1.5 s; tasks are often taken over by outbidding before the lease expires
- Coordinator loss slowed centralized missions (N=10: 22.9 ± 13.4 s against 14.2 s nominal) because drones fall back to uncoordinated local work
- Decentralized traffic at N=20 was 13–46 MB counted per link, against 2.5–2.9 MB counted per broadcast. Centralized traffic was 0.26 MB
- `R_c = 8` and `R_c = 16` gave identical results in almost every trial, because the swarm is fully connected at 8 in this arena

## Calibration candidates

- Run limits (three times the longest completed nominal trial): 690, 1089 and 1686 steps for N = 5, 10 and 20
- `d_max`: 106.7, twice the longest per-drone nominal distance of 53.4. With it, nominal results barely change (N=20 decentralized mission time 14.1 → 14.5 s; the others are unchanged to 0.05 s), because drones fly at most 25–53 units
- Seeds: the power check gives 34 pairs for a standardized effect of 0.5. This number does not depend on the pilot data. The pilot's paired standard deviations (for example 1.08 s for centralized against decentralized at N=20) only translate it into an absolute effect

## Open problems found

- **Failure cost is unavailable:** the matched-seed filter requires all three strategies to complete. Non-cooperative never completes under random or targeted failure, so no seed is retained, and `C_fail` and failure-condition mission times are empty in `analysis/`
- **Aligned-rank fallback:** most parametric models fail the residual checks. With R 4.3.3 and ARTool 0.11.2 installed, `analysis/` was regenerated: `rq1_mission`, `rq1_distance`, `rq2_completion`, `range_bytes` and `range_failure_bytes` use ARTool; `range_mission` and `range_failure_cost` pass the parametric checks; completion-rate models with constant values are marked `no_variance`; `rq2_failure_cost` has no matched observations (see above)
