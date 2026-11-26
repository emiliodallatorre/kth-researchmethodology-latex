"""Illustrative one-drone-per-target arrival demo, separate from research trials."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from typing import TypedDict

import numpy as np
from scipy.optimize import linear_sum_assignment
from swarm_sim.config import SimulationConfig
from swarm_sim.formation import offsets_for

from drone_swarm_sim.sim.world import FloatArray, Scenario


class ArrivalEvent(TypedDict):
    drone: int
    target: int
    step: int
    time: float
    position: list[float]


@dataclass
class ArrivalDemo:
    targets: FloatArray
    assignments: dict[int, int]
    positions: FloatArray
    arrivals: list[ArrivalEvent]
    dt: float
    arrival_radius: float


def simulate_arrivals(drones: int = 20, seed: int = 100, max_steps: int = 3000,
                      arrival_radius: float = 0.2) -> ArrivalDemo:
    if max_steps < 1 or not np.isfinite(arrival_radius) or arrival_radius <= 0:
        raise ValueError("max_steps and arrival_radius must be positive")
    scenario = Scenario.create(
        drones, seed, SimulationConfig(seek_weight=1.0, alignment_weight=0.0, cohesion_weight=0.0)
    )
    scenario.targets = offsets_for("grid", drones, spacing=2.2) + np.array([10.0, 0.0])
    costs = np.linalg.norm(
        scenario.world.swarm.positions[:, None] - scenario.targets[None, :], axis=2
    )
    rows, columns = linear_sum_assignment(costs)
    assignments = {int(row): int(column) for row, column in zip(rows, columns)}
    arrivals: list[ArrivalEvent] = []
    samples: list[FloatArray] = []

    def sample() -> None:
        positions = np.full((drones, 2), np.nan)
        positions[scenario.active_ids] = scenario.world.swarm.positions
        samples.append(positions)

    sample()
    for step in range(1, max_steps + 1):
        # Damping prevents the point-mass seek controller from orbiting its destination.
        scenario.world.swarm.velocities *= np.exp(-1.5 * scenario.world.config.dt)
        scenario.step({drone: assignments[drone] for drone in scenario.active_ids})
        reached = [
            (drone, scenario.world.swarm.positions[index].copy())
            for index, drone in enumerate(scenario.active_ids)
            if np.linalg.norm(
                scenario.world.swarm.positions[index] - scenario.targets[assignments[drone]]
            ) <= arrival_radius
        ]
        for drone, position in reached:
            arrivals.append({
                "drone": drone, "target": assignments[drone], "step": step,
                "time": step * scenario.world.config.dt, "position": position.tolist(),
            })
            scenario.remove_drone(drone)
        sample()
        if not scenario.active_ids:
            break
    else:
        raise RuntimeError(
            f"Demo did not finish after {max_steps} steps: "
            f"{len(scenario.active_ids)} drones still active"
        )
    return ArrivalDemo(scenario.targets, assignments, np.asarray(samples), arrivals,
                       scenario.world.config.dt, arrival_radius)


def render_video(demo: ArrivalDemo, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FFMpegWriter
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Polygon

    if not FFMpegWriter.isAvailable():
        raise RuntimeError("FFmpeg is required to render the arrival demo")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fps, stride, burst_frames = 20, 2, 14
    points = np.concatenate((demo.positions[0], demo.targets))
    lo, hi = points.min(axis=0) - 2, points.max(axis=0) + 2
    fig, ax = plt.subplots(figsize=(10, 6), facecolor="#f5f7fb")
    fig.subplots_adjust(top=0.80, bottom=0.17)
    ax.set_facecolor("#f5f7fb")
    ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), aspect="equal",
           xlabel="x (simulation units)", ylabel="y (simulation units)")
    ax.grid(alpha=0.15)
    fig.suptitle("Drone arrival demo", fontsize=20, fontweight="bold")
    fig.text(0.5, 0.88, "One drone per target | Cartoon burst on arrival, then removal",
             ha="center", fontsize=11)
    fig.text(0.5, 0.04, "Illustrative variant, not a localization experiment",
             ha="center", fontsize=10, color="#586174")
    open_targets = ax.scatter([], [], marker="x", s=55, c="#b57a24", label="Open target")
    done_targets = ax.scatter([], [], marker="s", s=45, c="#249979", label="Reached target")
    drones = ax.scatter([], [], marker="D", s=35, c="#3266b5", zorder=5, label="Active drone")
    arms = LineCollection([], colors="#3266b5", linewidths=1.6, zorder=4)
    links = LineCollection([], colors="#96accb", linestyles="dashed", linewidths=0.6, alpha=0.5)
    ax.add_collection(arms)
    ax.add_collection(links)
    fig.legend(loc="lower center", bbox_to_anchor=(0.5, 0.07), ncol=3, frameon=False)
    bursts = []
    angles = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    steps = list(range(0, len(demo.positions), stride))
    if steps[-1] != len(demo.positions) - 1:
        steps.append(len(demo.positions) - 1)
    steps.extend([steps[-1]] * (2 * fps))
    try:
        with FFMpegWriter(
            fps=fps, codec="libx264",
            extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
        ).saving(fig, output, dpi=120) as writer:
            seen = set()
            birth_frames = {}
            for frame, step in enumerate(steps):
                for burst in bursts:
                    burst.remove()
                bursts.clear()
                reached = {int(event["target"]) for event in demo.arrivals if event["step"] <= step}
                for event in demo.arrivals:
                    drone = int(event["drone"])
                    if event["step"] <= step and drone not in seen:
                        seen.add(drone)
                        birth_frames[drone] = frame
                    if drone not in birth_frames:
                        continue
                    age = frame - birth_frames[drone]
                    if age >= burst_frames:
                        continue
                    progress = age / burst_frames
                    radii = np.tile([0.35, 0.17], 8) * (1 + 2.2 * progress)
                    center = np.asarray(event["position"])
                    vertices = center + radii[:, None] * np.column_stack(
                        (np.cos(angles), np.sin(angles))
                    )
                    burst = Polygon(vertices, facecolor="#ffd35a", edgecolor="#ef7b36",
                                    linewidth=1.8, alpha=1 - progress, zorder=7)
                    ax.add_patch(burst)
                    bursts.append(burst)
                positions = demo.positions[step]
                active = np.flatnonzero(np.isfinite(positions).all(axis=1))
                drones.set_offsets(positions[active])
                arms.set_segments([
                    (position - delta, position + delta)
                    for position in positions[active]
                    for delta in (np.array([0.18, 0.18]), np.array([0.18, -0.18]))
                ])
                links.set_segments([
                    (positions[drone], demo.targets[demo.assignments[int(drone)]])
                    for drone in active
                ])
                open_targets.set_offsets(demo.targets[
                    [target for target in range(len(demo.targets)) if target not in reached]
                ])
                done_targets.set_offsets(demo.targets[sorted(reached)])
                ax.set_title(
                    f"Time {step * demo.dt:.1f} | {len(active)} active drones | "
                    f"{len(reached)}/{len(demo.targets)} targets reached",
                    fontsize=12,
                )
                writer.grab_frame()
    finally:
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--drones", type=int, default=20)
    parser.add_argument("--seed", type=int, default=100)
    args = parser.parse_args()
    if args.output.exists() or args.output.with_suffix(".json").exists():
        raise FileExistsError("Demo output already exists")
    demo = simulate_arrivals(args.drones, args.seed)
    render_video(demo, args.output)
    summary = {
        "kind": "illustrative_arrival_demo", "seed": args.seed, "drones": args.drones,
        "targets": len(demo.targets), "remaining_drones": 0,
        "steps": len(demo.positions) - 1, "dt": demo.dt,
        "movement": {"seek_weight": 1.0, "alignment_weight": 0.0,
                     "cohesion_weight": 0.0, "velocity_damping_rate": 1.5},
        "arrival_radius": demo.arrival_radius, "arrivals": demo.arrivals,
    }
    args.output.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
