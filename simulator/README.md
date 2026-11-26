# Drone task-allocation simulator

A reproducible 2D simulation comparing non-cooperative, centralized and decentralized
consensus-based task allocation in a drone swarm that localizes stationary targets, under
nominal operation and drone or coordinator failure. The model, design decisions and next steps
are in `PLAN.md`; the results are in `results/main/RESULTS.md`.

## Setup and checks

From `simulator/` (the repository devcontainer has Python, uv, R with ARTool and FFmpeg):

```sh
uv sync --locked
uv run check
```

`uv run check` runs the test suite, one trial per strategy, a small recorded batch with parallel
workers, the analysis, and the replay and video exports, then prints a pass/fail summary. It
exits non-zero on any failure. `uv run check --tests-only` runs only the tests. Steps that need
R with ARTool or FFmpeg are skipped when those are missing. CI runs the same command.

## Code layout

| Package | Contents |
|---|---|
| `drone_swarm_sim.sim` | Scenario and dynamics adapter (`world`), kernels, sensing, communication (`comms`), task cost (`costs`), failures, metrics, recording, trial loop (`trial`) |
| `drone_swarm_sim.strategies` | `non_cooperative`, `centralized`, `decentralized` (`auction`, `evidence`) |
| `drone_swarm_sim.experiments` | Batch runner (`batch`), pilot calibration (`pilot`), sensitivity configurations (`sensitivity`) |
| `drone_swarm_sim.analysis` | Summaries and analysis figures (`summary`), statistical models (`inference`), report figures (`report_figures`) |
| `drone_swarm_sim.visualization` | Browser replay (`replay`) and video (`video`) |
| `drone_swarm_sim.demos` | Illustrative arrival and strike demos; not research strategies |

## Run one trial

```sh
uv run python -m drone_swarm_sim --strategy decentralized --communication-radius 4 --seed 100 --drones 5 --steps 3000 --damping-rate 1 --failure targeted
```

This prints a JSON summary. Failures trigger after one third of the tasks are complete;
`--failure-step` injects at a fixed step instead. `--d-max` enables the battery-weighted cost.
Defaults are engineering values; the frozen research settings are in `configs/main.json`.

## Run a batch

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/main.json --output results/my-batch --workers 0
```

A configuration lists seeds, swarm sizes, strategies, failure conditions, communication radii and
run limits, and may set `failure_trigger`, `movement`, `damping_rate`, `sensing`,
`heartbeat_steps`, `timeout_steps` and `d_max` (see `configs/`).

- `--workers N` runs trials in N processes, and 0 uses every core; the output is identical to a serial run
- `--record` also writes event logs and trajectories, which are not committed
- `--resume` continues an interrupted clean-code batch

Every row records the Git commit, whether the source was dirty, and a configuration hash.
Existing output is never overwritten.

## Pilot, analysis and figures

```sh
uv run python -m drone_swarm_sim.experiments.pilot --input results/pilot/trials.csv --output results/pilot-timing
uv run python -m drone_swarm_sim.analysis.summary --input results/main/trials.csv --output results/main/analysis --inferential --power-check
uv run python -m drone_swarm_sim.analysis.report_figures --main results/main/trials.csv --sensitivity results/sensitivity --output results/report-figures
```

The pilot tool proposes run limits and `d_max` from a nominal pilot run with `d_max: null`.
The analysis checks completeness and settings, refuses dirty-code rows unless `--allow-dirty` is
given, and uses R's ARTool when parametric assumptions fail. Sensitivity configurations are
generated with `drone_swarm_sim.experiments.sensitivity --base configs/sensitivity-base.json
--values configs/sensitivity-values.json --output <directory>`, and each is then run as a batch.

## Kernel benchmark

```sh
uv run python -m drone_swarm_sim.experiments.kernel_benchmark --output results/kernel-benchmark
```

Times the Numba kernels against the same loops interpreted by Python, for 5 to 200 drones.

## Visualize a recorded trial

Run a batch with `--record` (for example `configs/showcase.json`). Then export trial 1, the first
data row of `trials.csv`, as an offline HTML replay or as an MP4 (needs FFmpeg):

```sh
uv run python -m drone_swarm_sim.visualization.replay --batch results/showcase --trial 1
uv run python -m drone_swarm_sim.visualization.video --batch results/showcase --trial 1 --output results/showcase/trial-1.mp4
```

`drone_swarm_sim.visualization.compare --batch <dir> --trials 1 2 4 --output <file>` renders several
trials of one seed stacked on a shared clock. Videos are stored with Git LFS. The `demos` package renders separate illustrative videos
(`python -m drone_swarm_sim.demos.arrival` or `.strike` with `--output`); they use simplified
rules and are not part of the experiment.
