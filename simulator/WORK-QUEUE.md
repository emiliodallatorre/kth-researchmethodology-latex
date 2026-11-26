# Simulator work queue

Scope: simulator code, experiments, analysis, and generated results only. The final report is out of scope.

## Current position

- The simulator, three allocation strategies, failure conditions, batch runner, recording, and analysis tooling are implemented
- The older nominal pilot predates source-tagged fusion and is not evidence for the current simulator
- A provisional, dirty-code nominal pilot completed 75/75 missions with no recorded collisions. The matched nominal/failure pilot produced 300 trials with no recorded collisions; its decentralized targeted-failure condition had one incomplete mission out of 45
- In the matched pilot, centralized missions finished before the scheduled failure in 4/5 seeds for N=5, 4/5 for N=10, and 1/5 for N=20. Random and targeted mission-time comparisons retained no fully matched seeds across all strategies because of skipped injections and incomplete missions
- The decentralized assignment consensus and auction use component-wide information without accounting for how drones obtain all of it. Communication comparisons are not validated until an implementable protocol and its message accounting are established
- The paired power check for a standardized effect of 0.5 suggests 34 pairs for a simple paired test, compared with the planned 30 seeds. Nominal completion-rate cells have zero variance, so their required sample size cannot be estimated from this pilot
- A bounded N=20 diagnostic (seed 100, radius 16, sensing radius 1.2, movement weights 1.0/0.1/0.05) completed 40/40 targets in 2,091 steps with no collisions. Sparse evidence updates and tree-routed assignment deltas reduced counted communication from 1.09 GB to 40.3 MB and runtime from 42.4 to 7.9 seconds; this is a performance check, not a pilot
- The full simulator test suite currently passes with 138 tests
- Pilot parameters are provisional; the pilot must be repeated after any behavior or analysis changes that affect results

## Work I can do

### 1. Stabilize and validate simulator behavior

- [ ] Diagnose the incomplete decentralized targeted-failure mission: N=5, seed 101, radius 8; repeated disconnections and false suspicions occurred before failure. The assigned drone continued moving near the remaining target, but its nearest recorded sample was about 1.30 units away with a sensing radius of 1.2. Samples are five steps apart, so the exact cause of noncompletion is not established
- [x] Fix confirmed allocation, movement, sensing, fusion, or completion defects with focused regression tests
- [ ] Replace or explicitly account for component-wide oracle knowledge in assignment consensus, announcer selection, and routing; validate the resulting decentralized communication protocol
- [ ] Validate paired initial states, deterministic observation noise, failure selection, coordinator loss, and failure recovery
- [ ] Check collision behavior and mission completion across the planned swarm sizes
- [ ] Re-run the focused and full simulator tests after fixes

### 2. Make experiment analysis trustworthy

- [x] Review failure-cost pairing and exclude or otherwise explicitly handle trials where the scheduled drone failure was not injected
- [x] Preserve the planned coordinator condition as a nominal control for strategies without a coordinator
- [x] Adapt inferential analysis for the single-swarm-size sensitivity design
- [x] Implement and mock-test the planned aligned-rank fallback when ANOVA assumptions fail
- [ ] Review summaries and figures for matched-seed exclusions, incomplete missions, units, labels, and uncertainty
- [ ] Test analysis using complete, incomplete, and deliberately insufficient example batches

The ARTool fallback still requires validation in an environment with `Rscript` and the
`ARTool` R package installed.

### 3. Re-run and freeze the pilot

- [ ] Create a clean, reproducible pilot configuration for nominal and failure conditions
- [ ] Tune provisional movement, sensing, heartbeat, timeout, battery-bid, failure-time, and run-limit settings
- [ ] Review the failure-time rule: its current median one-third-completion candidate leaves most N=5 and N=10 centralized missions unexposed. An earlier fixed per-size timing could improve exposure but changes the planned rule and requires user approval
- [ ] Review battery calibration: the largest nominal per-drone distance was about 353, suggesting `d_max` about 706 under the planned twice-maximum rule, rather than the provisional 100. Changing it changes decentralized bids and requires a new pilot
- [ ] Run the pilot, derive candidate failure timing and run limits, and calculate paired seed requirements
- [ ] Record the exact code version, configuration, completion rate, and runtime for review
- [ ] Prepare the main and sensitivity configurations after pilot settings are reviewed

### 4. Run the research batches

- [ ] Dry-run the reviewed configurations and verify that the analysis accepts the complete trial set
- [ ] Run the main experiment: 30 seeds × 3 swarm sizes × 4 failure conditions × 5 strategy/range variants = 1,800 trials
- [ ] Generate and run the planned sensitivity configurations in separate output directories
- [ ] Check that batches are complete, clean-code, reproducible, and paired as intended
- [ ] Generate descriptive summaries, inferential outputs, diagnostics, and figures from the verified batches

## Decisions and limits

- I can investigate and change simulator code, add focused tests, prepare configurations, run bounded pilot or analysis commands, and report findings
- I should not treat provisional settings as frozen or start the full 1,800-trial main batch until the settings are reviewed
- Long experiments may take substantial time and produce large result files; I can estimate runtime from a dry run before starting them
- The provisional pilot used source changes based on `d9e4f903cc56a7670b2e1fe8b49e0e891c4799e2`; the saved source patch has SHA-256 `7170a8903dc3b64fbd647f5b9a47425e392ddba677e083537c7c7629bbdb3d8e`. Results, analyses, and the patch are in `results/pilot-provisional-20261126/`; event logs and trajectories remain outside the repository
- I will not change the final report or compile LaTeX as part of this simulator-only work
- I will not commit or push changes unless asked
