# Pilot with communication radii 2, 4 and 8 (2026-11-26)

Rerun of `configs/pilot-failure.example.json` after the radii changed from 4/8/16 to 2/4/8, from clean commit `38e9545` (300 trials, 3 min 18 s). Settings are otherwise those of `../pilot-20261126/`.

- All centralized and decentralized missions completed, and no collisions were recorded
- `R_c = 2` splits the swarm: decentralized missions took about 1 s longer than at `R_c = 4` or `8`, with false re-auctions (14–81 per mission) and duplicate claims. Per-link traffic was lower (for example 2.7 MB against 35 MB at N=20)
- `R_c = 4` and `R_c = 8` still differ little in mission time but differ in traffic
- Run-limit candidates are unchanged: 690, 1089 and 1686 steps for N = 5, 10 and 20 (`timing/`)

These settings are frozen in `configs/main.json`, with 40 seeds and `d_max = 106.7`.
