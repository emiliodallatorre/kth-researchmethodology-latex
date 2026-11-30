# Second-experiment showcase video

Recorded trials of the second experiment (`configs/showcase-harsh.json`): seed 0, N = 20, 40% of the drones (8) failing at milestones from a sixth to two thirds of the targets, centralized station at the launch point with range 20, decentralized `R_c = 8`. Same frozen settings as `configs/main-harsh.json`, so these trials match the corresponding main-batch rows. Clean commit `756540b`.

| Strategy | Outcome |
|---|---|
| Non-cooperative | 32/40 targets; the failed drones' targets are never reassigned |
| Centralized, station range 20 | Complete in 24.9 s; the station falsely declared out-of-range drones failed 6 times |
| Decentralized, `R_c = 8` | Complete in 15.5 s |

`comparison-multiple40-n20-seed0-station20.mp4` shows the three trials stacked on a shared simulated clock (0.1 s per frame, positions recorded every 0.4 s and interpolated). The centralized panel shows the station, its range, and out-of-range drones as hollow dots. Rendered with:

```sh
uv run python -m drone_swarm_sim.visualization.compare --batch results/showcase-harsh --trials 1 2 3 --until 28 --output results/showcase-harsh/comparison-multiple40-n20-seed0-station20.mp4
```

Event logs and trajectories are not committed; rerun the batch with `--record` to regenerate them.
