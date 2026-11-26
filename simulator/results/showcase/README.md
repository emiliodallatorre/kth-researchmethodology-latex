# Showcase videos

Recorded copies of four main-design trials (`configs/showcase.json`): seed 0, N=10, targeted failure after one third of the tasks, the same frozen settings as `configs/main.json`. Because trials are deterministic, these match the corresponding main-batch rows. Code: `c9b26c0` (simulator source identical to the main-batch commit `e79c73e`).

| Video | Strategy | Outcome |
|---|---|---|
| `targeted-n10-seed0-non-cooperative.mp4` | Non-cooperative | 19/20 targets; the failed drone's target is never reassigned |
| `targeted-n10-seed0-centralized.mp4` | Centralized | Complete in 13.2 s; the failed drone's task was reassigned 1.12 s after the failure |
| `targeted-n10-seed0-decentralized-rc2.mp4` | Decentralized, `R_c = 2` | Complete in 16.5 s; another drone in a separate component already held the failed drone's task (duplicate claim), so recovery was immediate |
| `targeted-n10-seed0-decentralized-rc8.mp4` | Decentralized, `R_c = 8` | Complete in 15.7 s; the task was reclaimed 1.52 s after the failure |

`comparison-targeted-n10-seed0-rc8.mp4` shows the non-cooperative, centralized, and decentralized (`R_c = 8`) trials stacked on a shared simulated clock (0.1 s per frame, without pauses), rendered with:

```sh
uv run python -m drone_swarm_sim.visualization.compare --batch results/showcase --trials 1 2 4 --until 26 --output results/showcase/comparison-targeted-n10-seed0-rc8.mp4
```

Render more with `drone_swarm_sim.visualization.video` (see the simulator README). The burst and pauses are presentation effects only.
