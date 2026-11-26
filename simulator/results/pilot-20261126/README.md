# Pilot after the simulator fixes (2026-11-26)

Calibration pilot; not evidence for the report. Clean commit `f4d1af5`; seeds 100–104, N ∈ {5, 10, 20}, all strategies and failure conditions, decentralized `R_c` ∈ {4, 8, 16}, damping 1.0, battery disabled (`configs/pilot-failure.example.json`, 300 trials).

- `failure/`: trials. `timing/`: run-limit and `d_max` candidates. `nominal-dmax/`: nominal rerun with `d_max = 106.7`. `analysis/`: analysis with power check
- No collisions; every applicable failure injected; every centralized and decentralized mission complete
- Settings adopted: run limits 690, 1089 and 1686 steps; `d_max = 106.7`, which barely changes results; 40 seeds, from the power check (34 pairs for d = 0.5)
- Findings that changed the design: `R_c = 8` and `16` were indistinguishable, which led to the radii 2, 4 and 8 used in `../pilot-20261126-radii/`. Failure costs could not be matched with non-cooperative included, which led to comparing only the cooperative strategies under drone failure
